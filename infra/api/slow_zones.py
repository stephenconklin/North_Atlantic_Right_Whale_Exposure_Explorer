"""Right Whale Slow Zones and Dynamic Management Areas in effect now, from NOAA's service (Documents/DASHBOARD.md, "Slow zones").

A zone lasts about two weeks and NOAA keeps no history, so a copy in the database is out of date within days. The API asks
NOAA instead: at most every 6 hours, only when somebody asks for the zones, in the background (a visitor waits for NOAA only
when there is no list at all). The last good list is kept in a file the worker processes share, so the map and an area
report agree. The fetch uses one fixed address, no redirects, a time limit and a size limit, and the reply is checked before
it replaces the last good list. The pipeline's dated snapshot (s01c, s08) is never shown as current.

Which zones are in effect (rules read from NOAA's records and announcements, 2026-12-27):
  * EXPDATE '08-JAN-2027 00:00:01' is announced as "effective ... - January 7": the zone ends when that day starts, Eastern
    time, and its last day is the day before.
  * CANCELLED = 'extended': NOAA added a new record for the same area with a later date. The old one is left out when that
    record is in the list, else it stays until its own date. Any other CANCELLED value: left out.
  * Records with the same name, outline and date (a zone triggered twice) are one zone."""
import datetime, json, math, os, re, tempfile, threading, time, urllib.request
from zoneinfo import ZoneInfo

URL = ('https://services2.arcgis.com/C8EMgrsFcRFL6LrL/arcgis/rest/services/NEFSC_Dynamic_Management_Areas/FeatureServer/0/query'
       '?where=1%3D1&outFields=ID,NAME,EXPDATE,TRIGGERTYPE,CANCELLED&outSR=4326&f=geojson')
EASTERN = ZoneInfo('America/New_York')
MAX_AGE_S = 6 * 3600          # ask NOAA again after this long
RETRY_S = 300                 # after a failed attempt, wait this long before the next
TIMEOUT_S = 10
MAX_BYTES, MAX_ZONES, MAX_POINTS = 1_000_000, 200, 2000
LON, LAT = (-100.0, -30.0), (0.0, 75.0)            # the study region (app.py)
MONTHS = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
TRIGGER = {'a': 'acoustic detection', 'v': 'visual sighting'}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None          # a redirect becomes an HTTPError


def fetch(url=URL):
    req = urllib.request.Request(url, headers={'User-Agent': 'python-urllib', 'Accept': 'application/json'})
    t0, b = time.monotonic(), b''
    with urllib.request.build_opener(_NoRedirect).open(req, timeout=TIMEOUT_S) as r:
        while chunk := r.read1(65536):
            b += chunk
            if len(b) > MAX_BYTES: raise ValueError('reply too large')
            if time.monotonic() - t0 > TIMEOUT_S: raise TimeoutError('reply too slow')      # the socket timeout is per read
    return b


def _ends(text):
    """'08-JAN-2027 00:00:01' -> the moment the zone ends (aware datetime, Eastern time)."""
    m = re.fullmatch(r'\s*(\d{1,2})-([A-Za-z]{3})-(\d{4})(?:\s+(\d{2}):(\d{2}):(\d{2}))?\s*', str(text))
    if not m or m[2].upper() not in MONTHS: raise ValueError(f'date not understood: {str(text)[:40]!r}')
    return datetime.datetime(int(m[3]), MONTHS[m[2].upper()], int(m[1]), *(int(x or 0) for x in m.groups()[3:]), tzinfo=EASTERN)


def _rings(g):
    """A Polygon or MultiPolygon as [polygon[ring[point]]], every number checked."""
    if not isinstance(g, dict) or g.get('type') not in ('Polygon', 'MultiPolygon'): raise ValueError('not a polygon')
    polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
    out, n = [], 0
    for poly in polys:
        rings = []
        for ring in poly:
            pts = []
            for p in ring:
                x, y = float(p[0]), float(p[1])
                if not (math.isfinite(x) and math.isfinite(y) and LON[0] <= x <= LON[1] and LAT[0] <= y <= LAT[1]):
                    raise ValueError('coordinates outside the study region')
                pts.append([round(x, 5), round(y, 5)])
            n += len(pts)
            if len(pts) < 4 or pts[0] != pts[-1]: raise ValueError('ring not closed')
            if n > MAX_POINTS: raise ValueError('too many points')
            rings.append(pts)
        if not rings: raise ValueError('empty polygon')
        out.append(rings)
    if not out: raise ValueError('empty geometry')
    return out


def parse(b):
    """NOAA's reply -> the list of its records, checked. Anything not understood refuses the whole reply (the last good list
    stays): leaving out one zone silently would look like 'no zone here'. An empty list is a valid answer."""
    d = json.loads(b)
    if not isinstance(d, dict) or d.get('type') != 'FeatureCollection' or not isinstance(d.get('features'), list): raise ValueError('not a FeatureCollection')
    if d.get('exceededTransferLimit') or (d.get('properties') or {}).get('exceededTransferLimit'): raise ValueError('incomplete list')
    if len(d['features']) > MAX_ZONES: raise ValueError('too many zones')
    out = []
    for f in d['features']:
        p = f['properties']
        name = re.sub(r"[^\w .,()'&/\-]", '', str(p.get('NAME') or '')).strip()[:80]
        if not name: raise ValueError('a zone without a name')
        out.append({'id': int(p['ID']), 'name': name, 'ends': _ends(p['EXPDATE']).isoformat(), 'polygons': _rings(f['geometry']),
                    'trigger': TRIGGER.get(str(p.get('TRIGGERTYPE') or '').strip().lower()), 'cancelled': str(p.get('CANCELLED') or '').strip().lower()[:20]})
    return out


def _outline(z):
    """The zone's outline without regard to the point it starts from or its direction."""
    return frozenset((x, y) for poly in z['polygons'] for ring in poly for x, y in ring)


def in_effect(records, now):
    """The zones in effect at `now` (aware datetime), soonest to end first; rules in the module docstring."""
    ends = lambda z: datetime.datetime.fromisoformat(z['ends'])
    live = [z for z in records if ends(z) > now and z['cancelled'] in ('', 'extended')]
    out, seen = [], set()
    for z in sorted(live, key=lambda z: (ends(z), z['id'])):
        if z['cancelled'] == 'extended' and any(_outline(o) == _outline(z) and ends(o) > ends(z) for o in live): continue
        k = (z['name'], z['ends'], _outline(z))
        if k in seen: continue
        seen.add(k); out.append(z)
    return out


def last_day(z):
    """The last whole day a zone is in effect: '2027-01-07' for one that ends 2027-01-08 00:00:01."""
    return (datetime.datetime.fromisoformat(z['ends']).astimezone(EASTERN) - datetime.timedelta(seconds=2)).date()


def day_text(d): return f"{d:%b} {d.day}, {d.year}"


class Feed:
    """The last good list, refreshed from NOAA when it is old. One per worker process; the file is shared by the workers."""
    def __init__(self, path=None, get=fetch, clock=time.time):
        self.path = path or os.path.join(tempfile.gettempdir(), 'slow_zones.json')
        self.get, self.clock = get, clock
        self.lock, self.data, self.tried = threading.Lock(), None, None     # data: {'checked': epoch s, 'zones': [...]}

    def _load(self):
        """Take the shared file's list when it is newer (another worker asked NOAA)."""
        try:
            with open(self.path, encoding='utf-8') as fh: d = json.load(fh)
            if isinstance(d['zones'], list) and (self.data is None or d['checked'] > self.data['checked']): self.data = d
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def _old(self): return self.data is None or self.clock() - self.data['checked'] > MAX_AGE_S

    def _due(self): return self.tried is None or self.clock() - self.tried > RETRY_S

    def _refresh(self):
        """Ask NOAA once, unless another worker just did. Runs in its own thread; the caller took the lock. Never raises."""
        try:
            self._load()
            if not self._old() or not self._due(): return
            self.tried = self.clock()
            try:
                new = {'checked': self.clock(), 'zones': parse(self.get())}
            except Exception as e:                              # network, HTTP, JSON, an unknown date ...: keep the last good list
                print(f'slow zones: NOAA list not updated ({type(e).__name__}: {str(e)[:120]})', flush=True); return
            self.data = new
            try:
                tmp = f'{self.path}.{os.getpid()}'
                with open(tmp, 'w', encoding='utf-8') as fh: json.dump(new, fh)
                os.replace(tmp, self.path)
            except OSError:
                pass                                            # this worker still has the list
        finally:
            self.lock.release()

    def current(self):
        """{'available', 'checked' (ISO, UTC), 'stale', 'zones'}: zones in effect now. available False = no list at all."""
        if self._old(): self._load()
        if self._old() and self._due() and self.lock.acquire(blocking=False):
            threading.Thread(target=self._refresh, daemon=True).start()       # a list we have is used meanwhile
        # no list at all: wait for the attempt that is running (never for a retry that is not due)
        if self.data is None and self.lock.locked() and self.lock.acquire(timeout=TIMEOUT_S + 2): self.lock.release()
        d = self.data
        if d is None: return {'available': False, 'checked': None, 'stale': True, 'zones': []}
        now = self.clock()
        return {'available': True, 'checked': datetime.datetime.fromtimestamp(d['checked'], datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'stale': now - d['checked'] > 2 * MAX_AGE_S,
                'zones': in_effect(d['zones'], datetime.datetime.fromtimestamp(now, datetime.timezone.utc))}


def geojson(cur):
    """The /api/slow_zones answer: a FeatureCollection plus available, checked and stale."""
    return {'type': 'FeatureCollection', 'available': cur['available'], 'checked': cur['checked'], 'stale': cur['stale'],
            'features': [{'type': 'Feature', 'geometry': geometry(z), 'properties':
                          {'id': z['id'], 'name': z['name'], 'through': last_day(z).isoformat(), 'through_text': day_text(last_day(z)), 'trigger': z['trigger']}}
                         for z in cur['zones']]}


def geometry(z):
    p = z['polygons']
    return {'type': 'Polygon', 'coordinates': p[0]} if len(p) == 1 else {'type': 'MultiPolygon', 'coordinates': p}
