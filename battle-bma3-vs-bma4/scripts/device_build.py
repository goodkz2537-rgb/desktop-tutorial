# Builds device_sales.json from the daily_sales export (summed per shop/day/material by tsm_aggregate.js)
# and MAT_DATA: CUSTOM_CATEGORY 'APPLE IPHONE' -> iphone, 'INTER BRAND' -> interbrand, 'APPLE IPAD' -> ipad.
# iPad has its own column and counts toward Device Actual and %Ach; the target has no iPad part.
# Usage: python3 device_build.py AGG_TXT MAP OUT_JSON "PULLED_AT"
#   MAP is data/mat_device_map.json, or a MAT_DATA .xlsx (sheet MASTER, needs python-calamine).
import json, sys
agg_file, mat_file, out_file, pulled_at = sys.argv[1:5]
if mat_file.endswith('.json'):
    cat = json.load(open(mat_file, encoding='utf-8'))['map']
else:
    from python_calamine import CalamineWorkbook
    rows = CalamineWorkbook.from_path(mat_file).get_sheet_by_name('MASTER').to_python()
    cat = {str(r[0]).split('.')[0]: r[6] for r in rows[1:]}
codes = {c[-4:]: c for c in ['80100925','80101706','80101340','80101707','80101708','80101341','80101123','80101350',
         '80101066','80101418','80101632','80100805','80101070','80101709','80101296','80101071','80100481']}
out = {}
for e in open(agg_file).read().strip().split(';'):
    if not e.strip():
        continue
    s4, day, mat, status, qty = e.split()
    if status != 'PY':  # keep paid, billed lines only
        continue
    c = cat.get(mat)
    key = (codes[s4], '2026-12-' + day)
    d = out.setdefault(key, {'shop_code': key[0], 'date': key[1], 'iphone': 0, 'interbrand': 0, 'ipad': 0})
    if c == 'APPLE IPHONE': d['iphone'] += int(qty)
    elif c == 'INTER BRAND': d['interbrand'] += int(qty)
    elif c == 'APPLE IPAD': d['ipad'] += int(qty)
data = sorted(out.values(), key=lambda d: (d['shop_code'], d['date']))
json.dump({'rows': data, 'meta': [
    {'label': 'device_build.py', 'value': open(__file__).read(), 'type': 'code', 'lang': 'python'},
    {'label': 'Input', 'value': 'TSM daily_sales CSV, company 1003 Wire & Wireless, 18-21/12/2026, pulled ' + pulled_at},
    {'label': 'Classification', 'value': 'MAT_DATA1.xlsx, sheet MASTER, CUSTOM_CATEGORY'}]}, open(out_file, 'w'), ensure_ascii=False)
for d in data: print(d)
print('iphone', sum(d['iphone'] for d in data), 'inter', sum(d['interbrand'] for d in data), 'ipad', sum(d['ipad'] for d in data))
