"""Tests of the slow-zone feed (infra/api/slow_zones.py) without NOAA or the dashboard: made-up replies, a made-up clock and a
local web server. Run: Scripts/tests/py.sh Scripts/tests/test_slow_zones.py   (a few seconds; exit 1 on a FAIL)"""
import os, sys, json, time, datetime, tempfile, threading, http.server
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); sys.path.insert(0, ROOT + '/infra/api')
import slow_zones as SZ
N = [0, 0]
def check(t, what, ok, detail=''):
    N[0] += 1; N[1] += not ok; print(f"{'PASS' if ok else 'FAIL'}  {t}  {what}{': ' + str(detail) if detail != '' else ''}")
def box(x, y): return {'type': 'Polygon', 'coordinates': [[[x, y], [x + .7, y], [x + .7, y - .5], [x, y - .5], [x, y]]]}
def rec(i, name, exp, x=-70.0, y=42.0, canc=None, trig='a', geom=None):
    return {'type': 'Feature', 'geometry': geom or box(x, y), 'properties': {'ID': i, 'NAME': name, 'EXPDATE': exp, 'TRIGGERTYPE': trig, 'CANCELLED': canc}}
def reply(*r, **k): return json.dumps({'type': 'FeatureCollection', 'features': list(r), **k}).encode()
def at(y, m, d, h=12, mi=0, s=0): return datetime.datetime(y, m, d, h, mi, s, tzinfo=SZ.EASTERN)
ids = lambda b, now: [z['id'] for z in SZ.in_effect(SZ.parse(b), now)]
def refused(b):
    try: SZ.parse(b); return False
    except Exception: return True

# Z1 dates: NOAA's '08-JAN-2027 00:00:01' is announced as effective through January 7 (Eastern time)
b = reply(rec(1, 'A', '08-JAN-2027 00:00:01'))
check('Z1', 'in effect to the end of the day before EXPDATE, Eastern time; "through" is that day',
      ids(b, at(2027, 1, 7, 23, 59, 59)) == [1] and ids(b, at(2027, 1, 8, 0, 0, 1)) == [] and SZ.last_day(SZ.parse(b)[0]).isoformat() == '2027-01-07')
b = reply(rec(1, 'A', '02-JUL-2027 00:00:01'))
check('Z2', 'the same in summer time', ids(b, at(2027, 7, 1, 23, 59, 59)) == [1] and ids(b, datetime.datetime(2027, 7, 2, 4, 0, 1, tzinfo=datetime.timezone.utc)) == [])
# Z3 extended, cancelled, repeated
now = at(2026, 12, 27)
b = reply(rec(1, 'A', '30-DEC-2026 00:00:01', canc='extended'), rec(2, 'A', '08-JAN-2027 00:00:01'), rec(3, 'A', '08-JAN-2027 00:00:01'),
          rec(4, 'B', '30-DEC-2026 00:00:01', x=-74, canc='extended'), rec(5, 'C', '30-DEC-2026 00:00:01', x=-60, canc='cancelled'),
          rec(6, 'A', '03-JAN-2027 00:00:01', x=-69.9), rec(7, 'D', '20-DEC-2026 00:00:01', x=-65))
check('Z3', 'extended record dropped only when its replacement is listed; cancelled, expired and repeated records dropped; same name elsewhere kept',
      sorted(ids(b, now)) == [2, 4, 6], ids(b, now))
# Z4 replies that are refused as a whole; an empty list is valid
bad = {'not JSON': b'<html>', 'an ArcGIS error': b'{"error":{"code":500}}', 'unknown date': reply(rec(1, 'A', '2027-01-08')), 'no date': reply(rec(1, 'A', None)),
       'no name': reply(rec(1, '', '08-JAN-2027 00:00:01')), 'a point': reply(rec(1, 'A', '08-JAN-2027 00:00:01', geom={'type': 'Point', 'coordinates': [0, 0]})),
       'outside the region': reply(rec(1, 'A', '08-JAN-2027 00:00:01', x=10)), 'no geometry': json.dumps({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'geometry': None, 'properties': {'ID': 1, 'NAME': 'A', 'EXPDATE': '08-JAN-2027 00:00:01'}}]}).encode(),
       'one good, one bad': reply(rec(1, 'A', '08-JAN-2027 00:00:01'), rec(2, 'B', 'soon')), 'too many': reply(*[rec(i, 'A', '08-JAN-2027 00:00:01') for i in range(201)]),
       'cut short': reply(rec(1, 'A', '08-JAN-2027 00:00:01'), properties={'exceededTransferLimit': True})}
ok = [k for k, v in bad.items() if not refused(v)]
check('Z4', f'{len(bad)} malformed replies refused; an empty list accepted', not ok and SZ.parse(reply()) == [], ok or '')
check('Z5', 'markup in a zone name is removed', SZ.parse(reply(rec(1, '<img src=x onerror=alert(1)>Bay', '08-JAN-2027 00:00:01')))[0]['name'] == 'img srcx onerroralert(1)Bay')

# the feed: a made-up clock and source
tmp = tempfile.mkdtemp(); T = [at(2026, 12, 27).timestamp()]; calls = []; src = [reply(rec(1, 'A', '29-DEC-2026 00:00:01'), rec(2, 'B', '08-JAN-2027 00:00:01', x=-74))]
def get():
    calls.append(1)
    if isinstance(src[0], Exception): raise src[0]
    return src[0]
def settle(f):
    for _ in range(200):
        if f.lock.acquire(blocking=False): f.lock.release(); return
        time.sleep(.01)
def feed(name='a'): return SZ.Feed(os.path.join(tmp, name), get, lambda: T[0])
f = feed(); c = f.current()
check('Z6', 'first request asks NOAA and answers with the list', c['available'] and len(c['zones']) == 2 and len(calls) == 1 and not c['stale'])
f.current(); g = feed(); c = g.current()
check('Z7', 'within 6 hours nobody asks again; a second worker uses the shared file', len(calls) == 1 and len(c['zones']) == 2)
T[0] += SZ.MAX_AGE_S + 1; src[0] = reply(rec(3, 'C', '09-JAN-2027 00:00:01')); c = f.current(); first = [z['id'] for z in c['zones']]; settle(f); c = f.current()
check('Z8', 'after 6 hours: the old list at once, the new one next', first == [1, 2] and [z['id'] for z in c['zones']] == [3] and len(calls) == 2, first)
src[0] = OSError('NOAA down'); T[0] += SZ.MAX_AGE_S + 1; n = len(calls)
for _ in range(5): f.current(); settle(f)
check('Z9', 'NOAA down: the last good list stays, one attempt per 5 minutes', len(calls) == n + 1 and [z['id'] for z in f.current()['zones']] == [3])
src[0] = b'<html>'; T[0] = at(2027, 1, 8, 23).timestamp(); a = f.current(); settle(f); T[0] = at(2027, 1, 9, 1).timestamp(); z = f.current(); settle(f)
check('Z10', 'long outage with bad replies: marked stale, and zones still end on their date', len(a['zones']) == 1 and a['stale'] and z['available'] and z['zones'] == [])
src[0] = OSError('NOAA down'); h = feed('none'); n = len(calls); c = h.current(); h.current()
check('Z11', 'no list at all: "not available", not "no zones", and requests do not queue for NOAA', c['available'] is False and len(calls) == n + 1 and SZ.geojson(c)['available'] is False)
src[0] = reply(rec(9, 'E', '20-JAN-2027 00:00:01')); T[0] += SZ.RETRY_S + 1
check('Z12', 'it recovers by itself', [z['id'] for z in h.current()['zones']] == [9])
slow = SZ.Feed(os.path.join(tmp, 'slow'), lambda: (calls.append(1), time.sleep(.3), src[0])[2], lambda: T[0]); n = len(calls); out = []
th = [threading.Thread(target=lambda: out.append(len(slow.current()['zones']))) for _ in range(8)]; [t.start() for t in th]; [t.join() for t in th]
check('Z13', '8 first requests at once: one call to NOAA, all answered', len(calls) == n + 1 and out == [1] * 8, out)
open(os.path.join(tmp, 'bad'), 'w').write('{'); check('Z14', 'a damaged shared file is ignored', len(feed('bad').current()['zones']) == 1)

# the real fetch against a local server: size limit, no redirects, HTTP errors
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/redirect': self.send_response(302); self.send_header('Location', '/ok'); self.end_headers(); return
        if self.path == '/slow':
            self.send_response(200); self.end_headers()
            try:
                for _ in range(30): self.wfile.write(b'x'); time.sleep(.1)
            except OSError: pass
            return
        self.send_response(500 if self.path == '/error' else 200); self.end_headers(); self.wfile.write(b'x' * (SZ.MAX_BYTES + 10) if self.path == '/big' else b'ok')
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
def tryf(p):
    try: return SZ.fetch(f'http://127.0.0.1:{srv.server_port}{p}')
    except Exception as e: return type(e).__name__
r = {p: tryf(p) for p in ('/ok', '/redirect', '/error', '/big')}; SZ.TIMEOUT_S = 1; r['/slow'] = tryf('/slow')
check('Z15', 'the fetch refuses redirects, HTTP errors, oversized replies and replies that trickle in', r['/ok'] == b'ok' and r['/redirect'] == r['/error'] == 'HTTPError' and r['/big'] == 'ValueError' and r['/slow'] == 'TimeoutError', r)
print(f'{N[0]} checks, {N[1]} failed'); sys.exit(1 if N[1] else 0)
