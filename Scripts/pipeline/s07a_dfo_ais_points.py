"""Step 07a (run in QGIS). Sample points for DFO/Transport Canada AIS vessel density 2025 in each critical-habitat unit.
Every 5 km cell that a unit touches (cell fraction > 0): U.S. units 1 point at the cell centre; Canadian basins 4 points
(offsets 1.25 and 3.75 km from the cell corner), because the basins are small. 5,265 points in all.
Writes Data/raw/dfo_ais/dfo_ais_2025_points.csv; the sampler (s07b_dfo_ais_sample.py, plain Python, ~35 min) adds the
monthly values and writes Data/raw/dfo_ais/dfo_ais_2025_identify_samples.csv, which s07 reads.
Verification mode (RW_VERIFY=1) never writes Data/raw: the points go to Data/_verify/raw/ and must equal the raw file byte for
byte (recorded in Data/_verify/verification_results.csv)."""
PIPE = globals().get('PIPE') or __import__('os').environ.get('RW_PIPE', '/Users/stephenconklin/Documents/ConklinGeospatial/Projects/GITHub/North_Atlantic_Right_Whale_Exposure_Explorer/Scripts/pipeline')   # run_all passes PIPE (PIPE-14)
exec(open(PIPE + '/rw_common.py').read())
import pyproj
UNITS = ['Unit 1 Northeastern U.S. Foraging Area', 'Unit 2 Southeastern U.S. Calving Area', 'Grand Manan Basin (Bassin)', 'Roseway Basin (Bassin)']
to_ll = pyproj.Transformer.from_crs(CETMAP_P4, 'EPSG:4326', always_xy=True)
rows = []
for u in UNITS:
    f = cell_fraction(GPKG_IN, 'narw_critical_habitat_us_ca', f"unit = '{u}'")
    ca = 'Bassin' in u
    for r, c in np.argwhere(f > 0):
        x0, y0 = GT[0] + c * GT[1], GT[3] + r * GT[5]
        offs = [(dx, dy) for dx in (1250, 3750) for dy in (1250, 3750)] if ca else [(2500, 2500)]
        for k, (dx, dy) in enumerate(offs):
            lon, lat = to_ll.transform(x0 + dx, y0 - dy)
            rows.append([u, int(r), int(c), k, round(float(f[r, c]), 4), round(lon, 6), round(lat, 6)])
real = RAW + '/' + F('dfo_points')
out = PROJ + '/Data/_verify/raw/' + F('dfo_points') if VERIFY else real
write_csv(out, ['unit', 'row', 'col', 'pt', 'cell_fraction', 'lon', 'lat'], rows)
log('points', len(rows), '->', out)
if VERIFY:   # run_all compares Data/processed only, so this step checks its raw file itself
    import csv, time, filecmp
    same = os.path.exists(real) and filecmp.cmp(real, out, shallow=False)
    with open(PROJ + '/Data/_verify/verification_results.csv', 'a', newline='') as fh:
        csv.writer(fh).writerow([time.strftime('%Y-%m-%d %H:%M'), 's07a', 'DFO sample points = Data/raw (byte-identical)', 'PASS' if same else 'FAIL',
                                 f"{len(rows)} points" if same else 'the raw file is missing' if not os.path.exists(real) else f'{len(rows)} points; {out} differs from {real}'])
