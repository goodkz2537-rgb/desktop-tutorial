#!/usr/bin/env python3
"""Build the iPhone WK51 dashboard (index.html) and a LINE summary from TSM/Inventory CSV exports.

Usage:
  python3 build.py --sales daily_sales.csv --stock stock_balance_summary_by_product_report.csv \
                   --out ../index.html --line line.txt

Inputs that do not change during the week live next to this script:
  shops_dec.json      237 shops from Dec26_iPhone_By_Shop_2026-12-15.csv
                      [code, shop, region, area, type, target_month, target_todate_15, actual_mtd_15,
                       target_day_15, actual_day_15]
  target_wk51.json    Tactical Target WK51: daily target per Area, Mon..Sun
  iphone_master.json  MAT_DATA MASTER rows of CUSTOM_CATEGORY = APPLE IPHONE:
                      code -> [PRODUCT_TYPE, CUSTOM_MODEL, CUSTOM_CAPACITY]
  head.part / body.part / script.part   page template (script.part holds __DATA__)
"""
import argparse, collections, csv, datetime, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAM = ['18 Pro Max', '18 Pro', 'Duo', '17 Pro Max', '17 Pro', '17', 'Air', '17e', '16 Series', '15', 'N- อื่นๆ']
FM = {'IPHONE 18 PROMAX': 0, 'IPHONE 18 PRO': 1, 'IPHONE DUO': 2, 'IPHONE 17 PROMAX': 3, 'IPHONE 17 PRO': 4,
      'IPHONE 17': 5, 'IPHONE 17 AIR': 6, 'IPHONE 17E': 7, 'IPHONE 15': 9}
DESC_FM = {'18PROMAX': 0, '18PRO': 1, 'DUO': 2, '17PROMAX': 3, '17PRO': 4, '17': 5, 'AIR': 6, '17E': 7, '15': 9}
CAPS = ['128GB', '256GB', '512GB', '1TB', '2TB']
G18 = {0, 1, 2}
DN = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
W2, W3 = .2237 / 7, .2029 / 7  # Dec 8-7-7-9 weekly split: week 9-15 and week 16-22 (for MTD only)


def load(name):
    return json.load(open(os.path.join(HERE, name), encoding='utf-8'))


def read_csv(path):
    for enc in ('cp874', 'utf-8-sig'):
        try:
            with open(path, encoding=enc) as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    with open(path, encoding='cp874', errors='replace') as f:
        return list(csv.DictReader(f))


def classify(code, desc, master):
    """Return (family, capacity) for a sellable iPhone, else None."""
    m = master.get(code)
    if m:
        ptype, model, cap = m
        if ptype != 'FOR SALES':
            return None
        fam = FM.get(model, 8 if model.startswith('IPHONE 16') else 10)
    else:  # code not in MAT_DATA yet: fall back to the description
        d = desc.upper()
        if not d.startswith('H/S,IPH') or 'DEMO' in d or 'SEED' in d or d.startswith('DM'):
            return None
        mo = d.split(',')[1].replace('IPH', '').strip()
        fam = DESC_FM.get(mo, 8 if mo.startswith('16') else 10)
        cap = None
    if cap not in CAPS:
        p = desc.split(',')
        cap = p[2].strip() if len(p) > 2 else ''
    return fam, (CAPS.index(cap) if cap in CAPS else -1)


def build(sales_path, stock_path):
    S = load('shops_dec.json')
    tgt = load('target_wk51.json')
    master = load('iphone_master.json')
    start = datetime.date.fromisoformat(tgt['start'])
    days = [start + datetime.timedelta(i) for i in range(7)]
    idx = {s[0]: i for i, s in enumerate(S)}

    sales, asof, unmapped, new_codes = [], None, 0, collections.Counter()
    for r in read_csv(sales_path):
        if r.get('ORDER_STATUS') != 'Payment':
            continue
        code = (r.get('PRODUCT_CODE') or '').strip()
        inf = classify(code, r.get('DESCRIPTION', ''), master)
        if not inf:
            continue
        if code not in master:
            new_codes[r['DESCRIPTION']] += 1
        t = datetime.datetime.strptime(r['BILL_DATE'], '%m/%d/%Y %I:%M:%S %p')
        if t.date() not in days:
            continue
        if r['SHOP_CODE'] not in idx:
            unmapped += int(r['QTY'] or 1)
            continue
        for _ in range(int(r['QTY'] or 1)):
            sales.append([idx[r['SHOP_CODE']], t.day, t.hour, *inf])
        asof = max(asof or t, t)
    if asof is None:
        sys.exit('No iPhone sales for %s..%s in %s' % (days[0], days[-1], sales_path))

    # MTD up to 13 Dec = By Shop file MTD (to 15 Dec) - its 15 Dec actual - 14 Dec from daily sales
    d14 = collections.Counter(s[0] for s in sales if s[1] == 14)
    base = [max(0, s[7] - s[9] - d14[i]) for i, s in enumerate(S)]

    stk = collections.Counter()
    for r in read_csv(stock_path):
        if r.get('SHOP_CODE') not in idx:
            continue
        n = int(r.get('NET_BALANCE') or 0)
        if not n:
            continue
        inf = classify((r.get('PRODUCT_CODE') or '').strip(), r.get('PRODUCT_NAME', ''), master)
        if inf:
            stk[(idx[r['SHOP_CODE']], *inf)] += n

    tm_area = collections.Counter()
    for s in S:
        tm_area[s[3]] += s[5]
    missing = sorted({s[3] for s in S} - set(tgt['areas']))
    if missing:
        sys.exit('Areas missing from target file: %s' % missing)
    tw = [[round(tgt['areas'][s[3]][d] * s[5] / tm_area[s[3]], 4) for d in range(7)] for s in S]
    shops = [s[:10] + [base[i], tw[i]] for i, s in enumerate(S)]
    D = {'shops': shops, 'sales': sales, 'stock': [[a, b, c, n] for (a, b, c), n in stk.items()],
         'fam': FAM, 'caps': CAPS, 'asof': asof.strftime('%Y-%m-%d %H:%M'), 'unmapped': unmapped}
    return D, new_codes


def line_text(D):
    """Same summary as the page's 'Text for LINE' panel for WW, ranked by %ACH Day."""
    S, sales = D['shops'], D['sales']
    asof = datetime.datetime.strptime(D['asof'], '%Y-%m-%d %H:%M')
    day = asof.day
    frac = min(1, max(.05, (asof.hour + asof.minute / 60 - 10) / 10))
    live = frac < 1

    def agg(rows):
        ids = {r for r in rows}
        o = dict(n=len(rows), td=0, ad=0, tw=0, ttw=0, aw=0, tm=0, ttm=0, base=0)
        for i in rows:
            s = S[i]
            o['tm'] += s[5]; o['base'] += s[10]
            for k in range(7):
                d = 14 + k; t = s[11][k]
                o['tw'] += t
                if d < day: o['ttw'] += t
                if d == day: o['td'] += t; o['ttw'] += t * frac
            o['ttm'] += s[6] + (-(s[5] * W2) if day == 14 else sum(s[5] * W3 * (frac if d == day else 1) for d in range(16, day + 1)))
        shops_sold = set()
        for x in sales:
            if x[0] in ids and x[1] <= day:
                o['aw'] += 1
                if x[1] == day: o['ad'] += 1; shops_sold.add(x[0])
        o['nos'] = o['n'] - len(shops_sold)
        o['am'] = o['base'] + o['aw']
        return o

    pct = lambda a, b: a / b * 100 if b else None
    fp = lambda p: '—' if p is None else '%.1f%%' % p
    f0 = lambda n: '{:,}'.format(round(n))
    sg = lambda n: ('+' if round(n) > 0 else '') + f0(n)
    o = agg(list(range(len(S))))
    areas = collections.defaultdict(list)
    for i, s in enumerate(S): areas[s[3]].append(i)
    A = []
    for k, v in areas.items():
        a = agg(v); a['key'] = k; a['p'] = pct(a['ad'], a['td']); A.append(a)
    A.sort(key=lambda a: (-round(a['p'] if a['p'] is not None else -1, 1), -a['ad']))
    fam = collections.Counter(); famw = collections.Counter()
    for x in sales:
        if x[1] <= day:
            famw[x[3]] += 1
            if x[1] == day: fam[x[3]] += 1
    dl = '%s %d Dec' % (DN[asof.weekday()], day)
    t = ['🎯 iPhone WK51 — %s%s' % (dl, ' (ณ %s น.)' % asof.strftime('%H:%M') if live else ''), 'WW', '',
         '🗓 วันนี้', 'Target %s | Actual %s | %%Ach %s | Gap %s' % (f0(o['td']), f0(o['ad']), fp(pct(o['ad'], o['td'])), sg(o['ad'] - o['td'])),
         'No Sale %d/%d ร้าน' % (o['nos'], o['n']), '',
         '📊 WK51 (WTD)', 'Target WK51 %s | Actual %s (%s)' % (f0(o['tw']), f0(o['aw']), fp(pct(o['aw'], o['tw']))),
         'Target ถึงวันที่ %s | %%Ach %s | Gap %s' % (f0(o['ttw']), fp(pct(o['aw'], o['ttw'])), sg(o['aw'] - o['ttw']))]
    left = 20 - day + (1 - frac if live else 0)
    if left > 0:
        t.append('ต้องขายเฉลี่ย %s เครื่อง/วัน' % f0(-(-max(0, o['tw'] - o['aw']) // left)))
    t += ['', '📅 MTD Dec', 'Actual %s / Target ถึงวันที่ %s (%s)' % (f0(o['am']), f0(o['ttm']), fp(pct(o['am'], o['ttm']))), '',
          '📱 By Model (วันนี้ / WTD)'] + ['%s %d / %d' % (FAM[f], fam[f], famw[f]) for f in range(len(FAM)) if famw[f]]
    ln = lambda a: '%s %s (%d/%s)' % (a['key'], fp(a['p']), a['ad'], f0(a['td']))
    t += ['', '▲ TOP 3 Area (%ACH Day)'] + ['%s %s' % (m, ln(a)) for m, a in zip(['🥇', '🥈', '🥉'], A[:3])]
    t += ['', '▼ BOTTOM 3 Area (%ACH Day)'] + ['🔻 ' + ln(a) for a in A[::-1][:3]]
    return '\n'.join(t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sales', required=True)
    ap.add_argument('--stock', required=True)
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'index.html'))
    ap.add_argument('--line', default=None)
    a = ap.parse_args()
    D, new_codes = build(a.sales, a.stock)
    page = (open(os.path.join(HERE, 'head.part'), encoding='utf-8').read()
            + open(os.path.join(HERE, 'body.part'), encoding='utf-8').read()
            + open(os.path.join(HERE, 'script.part'), encoding='utf-8').read().replace(
                '__DATA__', json.dumps(D, ensure_ascii=False, separators=(',', ':'))))
    open(a.out, 'w', encoding='utf-8').write(page)
    txt = line_text(D)
    if a.line:
        open(a.line, 'w', encoding='utf-8').write(txt)
    print('asof', D['asof'], '| sales', len(D['sales']), '| stock', sum(x[3] for x in D['stock']),
          '| unmapped shop units', D['unmapped'])
    if new_codes:
        print('codes not in MAT_DATA (classified by description):', dict(new_codes))
    print('-----')
    print(txt)


if __name__ == '__main__':
    main()
