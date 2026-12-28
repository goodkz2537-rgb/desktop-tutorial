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
import argparse, collections, csv, datetime, glob, json, os, sys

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


def load_targets():
    T = []
    for f in sorted(glob.glob(os.path.join(HERE, 'target_wk*.json'))):
        t = json.load(open(f, encoding='utf-8'))
        t['start_date'] = datetime.date.fromisoformat(t['start'])
        t['ndays'] = int(t.get('days', 7))  # a short week (e.g. WK53 = 28-31 Dec) sets "days"
        t['end_date'] = t['start_date'] + datetime.timedelta(t['ndays'] - 1)
        T.append(t)
    return sorted(T, key=lambda t: t['start_date'])


def build(sales_path, stock_path):
    """Return ([D per week that has started], new_codes). Sales are read once for all weeks."""
    S = load('shops_dec.json')
    master = load('iphone_master.json')
    idx = {s[0]: i for i, s in enumerate(S)}
    targets = load_targets()
    mtd_from = datetime.date(2026, 12, 14)
    last_day = max(t['end_date'] for t in targets)

    allsales, unmapped, new_codes, times = [], 0, collections.Counter(), []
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
        if not (mtd_from <= t.date() <= last_day):
            continue
        if r['SHOP_CODE'] not in idx:
            unmapped += int(r['QTY'] or 1)
            continue
        for _ in range(int(r['QTY'] or 1)):
            allsales.append([idx[r['SHOP_CODE']], t.day, t.hour, *inf])
            times.append(t)
    if not allsales:
        sys.exit('No iPhone sales from %s in %s' % (mtd_from, sales_path))
    asof_all = max(times)
    no_mtd = min(times).date() > mtd_from

    # MTD up to 13 Dec = By Shop file MTD (to 15 Dec) - its 15 Dec actual - 14 Dec from daily sales
    d14 = collections.Counter(s[0] for s in allsales if s[1] == 14)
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
    stock = [[a, b, c, n] for (a, b, c), n in stk.items()]

    tm_area = collections.Counter()
    for s in S:
        tm_area[s[3]] += s[5]
    out = []
    started = [{'week': t['week'], 'start': t['start_date'].day, 'end': t['end_date'].day}
               for t in targets if t['start_date'] <= asof_all.date()]
    for tgt in targets:
        st = tgt['start_date']; en = tgt['end_date']; nd = tgt['ndays']
        if st > asof_all.date():
            continue
        missing = sorted({s[3] for s in S} - set(tgt['areas']))
        if missing:
            sys.exit('Areas missing from %s target: %s' % (tgt['week'], missing))
        wk_times = [t for t in times if st <= t.date() <= en]
        if not wk_times:
            print('skip %s: no sales in file for %s..%s' % (tgt['week'], st, en)); continue
        keep = [k for k, t in enumerate(times) if t.date() <= en]
        sales = [allsales[k] for k in keep]
        day_last = {}
        for t in wk_times:
            day_last[t.day] = max(day_last.get(t.day, t), t)
        tw = [[round(tgt['areas'][s[3]][d] * s[5] / tm_area[s[3]], 4) for d in range(nd)] for s in S]
        out.append({'shops': [s[:10] + [base[i], tw[i]] for i, s in enumerate(S)], 'sales': sales,
                    'stock': stock, 'fam': FAM, 'caps': CAPS, 'week': tgt['week'], 'start': st.day, 'ndays': nd,
                    'note': tgt.get('note', ''), 'noMtd': no_mtd,
                    'asof': max(wk_times).strftime('%Y-%m-%d %H:%M'), 'unmapped': unmapped,
                    'dayLast': {d: v.strftime('%H:%M') for d, v in day_last.items()}})
    return out, new_codes, started, build_battle(S, allsales, times, asof_all), build_models(S, allsales, times, asof_all)


# Model summary page (models.html): columns like the WW by-model table
MCOLS = [('Pro', '18'), ('ProMax', '18'), ('Duo', '18'), ('Normal', '17'), ('Air', '17'), ('Pro', '17'),
         ('ProMax', '17'), ('15 / N-', '15')]
FAM2COL = {1: 0, 0: 1, 2: 2, 5: 3, 6: 4, 4: 5, 3: 6, 7: 7, 8: 7, 9: 7, 10: 7}


def build_models(S, allsales, times, asof_all):
    """Per battle day: units per Area per model column, same weekday last week, and model targets
    (Battle total x last week's WW model mix, largest remainder so they add up to the total)."""
    if not os.path.exists(os.path.join(HERE, 'battle_dec26.json')):
        return None
    cfg = load('battle_dec26.json')
    days = [datetime.date.fromisoformat(d) for d in cfg['days']]
    lwd = {d - datetime.timedelta(7): d for d in days}
    n = len(MCOLS)
    act = collections.defaultdict(lambda: collections.defaultdict(lambda: [0] * n))
    lw = collections.defaultdict(lambda: collections.defaultdict(lambda: [0] * n))
    day_last = {}
    for x, t in zip(allsales, times):
        c = FAM2COL[x[3]]; a = S[x[0]][3]
        if t.date() in days:
            act[t.day][a][c] += 1
            day_last[t.day] = max(day_last.get(t.day, t), t)
        elif t.date() in lwd:
            lw[lwd[t.date()].day][a][c] += 1
    tgt = {}
    for d in days:
        mix = [sum(v[c] for v in lw[d.day].values()) for c in range(n)]
        tot = sum(mix) or 1
        exact = [cfg['total_per_day'] * m / tot for m in mix]
        ints = [int(e) for e in exact]
        for c in sorted(range(n), key=lambda c: -(exact[c] - ints[c]))[:cfg['total_per_day'] - sum(ints)]:
            ints[c] += 1
        tgt[d.day] = ints
    reg = {x[3]: x[2] for x in S}
    return {'days': [{'date': d.isoformat(), 'day': d.day, 'lw': (d - datetime.timedelta(7)).day} for d in days],
            'total': cfg['total_per_day'], 'cols': [{'label': l, 'grp': g} for l, g in MCOLS],
            'areas': [{'a': a, 'r': reg[a], 't': t} for a, t in cfg['target_per_day'].items()],
            'act': {d: dict(v) for d, v in act.items()}, 'lw': {d: dict(v) for d, v in lw.items()}, 'tgt': tgt,
            'asof': asof_all.strftime('%Y-%m-%d %H:%M'),
            'dayLast': {d: v.strftime('%H:%M') for d, v in day_last.items()}}


def render_models(M, weeks):
    rng = '%d–%d Dec' % (M['days'][0]['day'], M['days'][-1]['day'])
    head = open(os.path.join(HERE, 'head.part'), encoding='utf-8').read().replace('iPhone __WK__', 'สรุปรายรุ่น iPhone ' + rng)
    body = open(os.path.join(HERE, 'models.part'), encoding='utf-8').read()
    for k, v in {'__TOTAL__': '{:,}'.format(M['total']), '__RANGE__': rng, '__PAGES__': pages_html(weeks, 'models')}.items():
        body = body.replace(k, v)
    return head + body.replace('__DATA__', json.dumps(M, ensure_ascii=False, separators=(',', ':')))


def build_battle(S, allsales, times, asof_all):
    """Battle page data (battle_dec26.json): units per Area per battle day, shops with a sale."""
    if not os.path.exists(os.path.join(HERE, 'battle_dec26.json')):
        return None
    cfg = load('battle_dec26.json')
    days = [datetime.date.fromisoformat(d) for d in cfg['days']]
    gof = {a: g['key'] for g in cfg['groups'] for a in g['areas']}
    missing = sorted({s[3] for s in S} - set(gof))
    if missing:
        sys.exit('Areas missing from battle groups: %s' % missing)
    nshop = collections.Counter(s[3] for s in S)
    tm_area = collections.Counter()
    for x in S:
        tm_area[x[3]] += x[5]
    sact = collections.defaultdict(collections.Counter)
    act = collections.defaultdict(collections.Counter)
    sold = collections.defaultdict(lambda: collections.defaultdict(set))
    day_last = {}
    for x, t in zip(allsales, times):
        if t.date() in days:
            a = S[x[0]][3]
            act[a][t.day] += 1
            sold[a][t.day].add(x[0])
            sact[x[0]][t.day] += 1
            day_last[t.day] = max(day_last.get(t.day, t), t)
    reg = {x[3]: x[2] for x in S}
    areas = [{'a': a, 't': cfg['target_per_day'][a], 'g': gof[a], 'shops': nshop[a], 'r': reg[a]}
             for a in sorted(gof, key=lambda a: -cfg['target_per_day'][a])]
    return {'days': cfg['days'], 'total': cfg['total_per_day'], 'psrc': cfg['portion_source'],
            'groups': cfg['groups'], 'areas': areas,
            'act': {a: dict(c) for a, c in act.items()},
            'sold': {a: {d: len(v) for d, v in c.items()} for a, c in sold.items()},
            # shops: [code, shop, region, area, daily target (Area battle target x shop's WK51 share), {day: units}]
            'shops': [[x[0], x[1], x[2], x[3], round(cfg['target_per_day'][x[3]] * x[5] / tm_area[x[3]], 2),
                       dict(sact.get(i, {}))] for i, x in enumerate(S)],
            'asof': asof_all.strftime('%Y-%m-%d %H:%M'),
            'dayLast': {d: v.strftime('%H:%M') for d, v in day_last.items()}}


def battle_line(B):
    """Same text as the battle page's LINE box for the latest battle day that has started."""
    asof = datetime.datetime.strptime(B['asof'], '%Y-%m-%d %H:%M')
    days = [datetime.date.fromisoformat(d) for d in B['days']]
    st = [d for d in days if d <= asof.date()]
    if not st:
        return ''
    d = st[-1]; dd = d.day
    fin = asof.date() > d or asof.hour >= 21
    act = lambda a: B['act'].get(a['a'], {}).get(dd, 0)
    pf = lambda a, b: '%.1f%%' % (int(a / b * 1000 + 0.5) / 10) if b else '—'  # half up, like JS toFixed
    ta = sum(act(a) for a in B['areas']); tt = sum(a['t'] for a in B['areas'])
    gap = ta - tt
    t = ['⚔️ Battle iPhone — %s %d Dec' % (DN[d.weekday()], dd),
         'Data as of %02d/12 %s น.%s' % (dd, B['dayLast'].get(dd, B['asof'][11:]), ' · จบวัน' if fin else ''), '',
         '🎯 รวม: Target {:,} · Actual {:,}'.format(tt, ta),
         '%%Ach %s · Gap %s' % (pf(ta, tt), ('+' if gap > 0 else '') + '{:,}'.format(gap))]
    for g in B['groups']:
        r = sorted([a for a in B['areas'] if a['g'] == g['key']],
                   key=lambda a: (-round(act(a) / a['t'] * 1000), -act(a), a['a']))
        t += ['', '🏆 %s (Voucher {:,})'.format(g['prize']) % g['label']]
        for i, a in enumerate(r):
            t.append('%d. %s %d/%d = %s%s' % (i + 1, a['a'], act(a), a['t'], pf(act(a), a['t']),
                                            ((' 🥇' if fin else ' 🥇 นำอยู่') if i == 0 and act(a) > 0 else '')))
    return '\n'.join(t)


def render_battle(B, weeks):
    rng = '%d–%d Dec' % (datetime.date.fromisoformat(B['days'][0]).day, datetime.date.fromisoformat(B['days'][-1]).day)
    head = open(os.path.join(HERE, 'head.part'), encoding='utf-8').read().replace('iPhone __WK__', 'Battle iPhone ' + rng)
    body = open(os.path.join(HERE, 'battle.part'), encoding='utf-8').read()
    for k, v in {'__TOTAL__': '{:,}'.format(B['total']), '__RANGE__': rng, '__PSRC__': B['psrc'],
                 '__PAGES__': pages_html(weeks, 'battle', B)}.items():
        body = body.replace(k, v)
    return head + body.replace('__DATA__', json.dumps(B, ensure_ascii=False, separators=(',', ':')))


def line_text(D):
    """Same text as the page's 'Text for LINE' panel for WW on the latest day."""
    S, sales = D['shops'], D['sales']
    asof = datetime.datetime.strptime(D['asof'], '%Y-%m-%d %H:%M')
    day = asof.day
    k = day - D['start']
    wk, st = D['week'], D['start']
    pct = lambda a, b: a / b * 100 if b else None
    fp = lambda p: '—' if p is None else '%.1f%%' % p
    f0 = lambda n: '{:,}'.format(round(n))
    sg = lambda n: ('+' if round(n) > 0 else '') + f0(n)
    ad = collections.Counter(x[0] for x in sales if x[1] == day)
    def grp(key):
        g = collections.OrderedDict()
        for i, s in enumerate(S):
            a = g.setdefault(s[key], {'key': s[key], 'td': 0, 'ad': 0})
            a['td'] += s[11][k]; a['ad'] += ad[i]
        for a in g.values(): a['p'] = pct(a['ad'], a['td'])
        return list(g.values())
    td = sum(s[11][k] for s in S); tot = sum(ad.values())
    regs = sorted(grp(2), key=lambda a: -(a['p'] if a['p'] is not None else -1))
    A = sorted(grp(3), key=lambda a: (-round(a['p'] if a['p'] is not None else -1, 1), -a['ad']))
    n = len(A)
    ar = lambda a: '%s %s/%s = %s' % (a['key'], f0(a['ad']), f0(a['td']), fp(a['p']))
    tm = D.get('dayLast', {}).get(day) or asof.strftime('%H:%M')
    t = ['iPhone %s (%d–%d Dec) — %s %d Dec' % (wk, st, st + D.get('ndays', 7) - 1, DN[asof.weekday()], day),
         'Data as of %02d/12 %s น. · %s' % (day, tm, wk), '',
         '🎯 วันนี้: Target %s · Actual %s' % (f0(td), f0(tot)),
         '%%Ach Day %s · Gap %s' % (fp(pct(tot, td)), sg(tot - td)), '', '',
         '📍 Region (วันนี้)'] + ['%s: %s / %s = %s' % (g['key'], f0(g['ad']), f0(g['td']), fp(g['p'])) for g in regs]
    t += ['', '▲ TOP 3 Area (%Ach Day)'] + ['%d. %s' % (i + 1, ar(a)) for i, a in enumerate(A[:3])]
    t += ['', '▼ BOTTOM 3 Area (%Ach Day)'] + ['%d. %s' % (n - i, ar(a)) for i, a in enumerate(A[::-1][:3])]
    fam = collections.Counter(x[3] for x in sales if x[1] == day)
    t += ['', '📦 By Model (วันนี้)'] + ['iPhone %s: %d' % (FAM[f].replace('N- อื่นๆ', 'อื่นๆ'), c) for f, c in sorted(fam.items(), key=lambda kv: (-kv[1], kv[0]))]
    return '\n'.join(t)


BATTLE = None
MODELS = None


def pages_html(weeks, cur, B=None):
    B = B or BATTLE
    h = ''.join('<a class="page%s" href="%s"%s>🎯 iPhone %s<small>%d–%d Dec</small></a>' % (
        ' cur' if w['week'] == cur else '', w['week'].lower() + '.html',
        ' aria-current="page"' if w['week'] == cur else '', w['week'], w['start'], w.get('end', w['start'] + 6)) for w in weeks)
    if B:
        ds = [datetime.date.fromisoformat(d).day for d in B['days']]
        h += '<a class="page%s" href="battle.html"%s>⚔️ Battle iPhone<small>%d–%d Dec</small></a>' % (
            ' cur' if cur == 'battle' else '', ' aria-current="page"' if cur == 'battle' else '', ds[0], ds[-1])
    if MODELS:
        ds = [d['day'] for d in MODELS['days']]
        h += '<a class="page%s" href="models.html"%s>📱 สรุปรายรุ่น<small>%d–%d Dec</small></a>' % (
            ' cur' if cur == 'models' else '', ' aria-current="page"' if cur == 'models' else '', ds[0], ds[-1])
    return h


def render(D, weeks):
    wk, st = D['week'], D['start']
    pages = pages_html(weeks, wk)
    a = D['shops']
    nd = D.get('ndays', 7)
    tday = [round(sum(s[11][d] for s in a)) for d in range(nd)]
    if nd == 7:
        split = 'จ.–ศ. %s/วัน · ส.–อา. %s/วัน · รวม %s' % ('{:,}'.format(tday[0]), '{:,}'.format(tday[5]), '{:,}'.format(sum(tday)))
    else:
        split = '%d วัน · วันละ %s · รวม %s' % (nd, '{:,}'.format(tday[0]), '{:,}'.format(sum(tday)))
    tnote = ('%s: เป้ารายวันของแต่ละ Area (%s) กระจายลงร้านตามสัดส่วน Target เดือน Dec '
             'ของร้านใน Area เดียวกัน (ผลรวมรายร้านเท่ากับเป้า Area พอดี)') % (D['note'] or ('Target ' + wk), split)
    rep = {'__WK__': wk, '__RANGE__': '%d–%d Dec' % (st, st + nd - 1), '__START__': str(st),
           '__TNOTE__': D['note'] or ('Target ' + wk), '__TARGETNOTE__': tnote, '__PAGES__': pages}
    html = ''
    for part in ('head.part', 'body.part'):
        t = open(os.path.join(HERE, part), encoding='utf-8').read()
        for k, v in rep.items():
            t = t.replace(k, v)
        html += t
    return html + open(os.path.join(HERE, 'script.part'), encoding='utf-8').read().replace(
        '__DATA__', json.dumps(D, ensure_ascii=False, separators=(',', ':')))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sales', required=True)
    ap.add_argument('--stock', required=True)
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'index.html'),
                    help='index page (current week); wkNN.html pages go next to it')
    ap.add_argument('--line', default=None)
    ap.add_argument('--battle-line', default=None)
    a = ap.parse_args()
    global BATTLE, MODELS
    weeks, new_codes, started, BATTLE, MODELS = build(a.sales, a.stock)
    if not weeks:
        sys.exit('No week has started yet for the sales in the file')
    outdir = os.path.dirname(os.path.abspath(a.out))
    for D in weeks:
        open(os.path.join(outdir, D['week'].lower() + '.html'), 'w', encoding='utf-8').write(render(D, started))
    if BATTLE:
        open(os.path.join(outdir, 'battle.html'), 'w', encoding='utf-8').write(render_battle(BATTLE, started))
        bt = battle_line(BATTLE)
        if a.battle_line:
            open(a.battle_line, 'w', encoding='utf-8').write(bt)
        print('battle.html written | battle text:\n' + (bt or '(battle not started yet)') + '\n-----')
    if MODELS:
        open(os.path.join(outdir, 'models.html'), 'w', encoding='utf-8').write(render_models(MODELS, started))
        print('models.html written | targets', MODELS['tgt'])
    cur = weeks[-1]
    open(a.out, 'w', encoding='utf-8').write(render(cur, started))
    txt = line_text(cur)
    if a.line:
        open(a.line, 'w', encoding='utf-8').write(txt)
    print('asof', cur['asof'], '| week', cur['week'], '| sales', sum(1 for x in cur['sales'] if x[1] >= cur['start']),
          '| stock', sum(x[3] for x in cur['stock']), '| unmapped shop units', cur['unmapped'],
          '| pages', ','.join(w['week'] for w in weeks), '| MTD', 'off' if cur['noMtd'] else 'on')
    if new_codes:
        print('codes not in MAT_DATA (classified by description):', dict(new_codes))
    print('-----')
    print(txt)


if __name__ == '__main__':
    main()
