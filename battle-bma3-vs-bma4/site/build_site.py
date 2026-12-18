#!/usr/bin/env python3
"""Build the static GitHub Pages copy of the Battle dashboard (battle-bma3-vs-bma4/index.html).

Usage (from the battle-bma3-vs-bma4 folder):
  python3 site/build_site.py --post site/raw/post_sheet.json --tol site/raw/tol_sheet.json \
      --targets data/targets.json --device data/device_sales.json --built "2026-12-18 13:50"

--post / --tol are Google Sheets values.get answers ({"values": [[...]]}) of
  '8 DAY'!A1:AD100 and 'Dashbroad 8day Ranking'!A1:AD100.
The page itself is dashboard/index.html, run through the small runtime stand-in in site/shell.html.
Only the header row and the BMA III / BMA IV shop rows of each sheet are kept in the page.
"""
import argparse, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONTS = {'725268d50c698f307f9b9a5e1ddafaa7': 'thai-400', 'ef057bc5d1d69cf785d7862391d7f5bd': 'thai-500',
         '155ea4f851ef5ff244f0947df441eeda': 'thai-700', 'e1313412d76dd9fe59f7d26dd94b5cd4': 'latin-400',
         '1aff7e1dbdb9e2b14f90a52a086eff97': 'latin-500', '22f00b023a2044e73b1625448c039713': 'latin-700'}
AREAS = ('BMA III - North East', 'BMA IV - South East')


def sheet_rows(path):
    vals = json.load(open(path, encoding='utf-8'))['values']
    keep = []
    for r in vals:
        cells = [str(c).strip() for c in r]
        is_head = any(c in ('18', 'Date 18') for c in cells[8:]) and any(c in ('19', 'Date 19') for c in cells[8:])
        is_shop = len(r) > 5 and re.fullmatch(r'\d{8}', cells[1] if len(cells) > 1 else '') and cells[5] in AREAS
        if is_shop or (is_head and not keep):
            keep.append(r)
    if not keep or sum(1 for r in keep if len(r) > 5 and str(r[5]).strip() in AREAS) != 17:
        raise SystemExit('expected a header row and 17 BMA III/IV shops in ' + path)
    return {'values': keep}


def main():
    ap = argparse.ArgumentParser()
    for a in ('post', 'tol', 'targets', 'device', 'built'):
        ap.add_argument('--' + a, required=True)
    ap.add_argument('--out', default=os.path.join(ROOT, 'index.html'))
    o = ap.parse_args()
    page = open(os.path.join(ROOT, 'dashboard', 'index.html'), encoding='utf-8').read()
    for blob, name in FONTS.items():  # Sarabun files are kept in dashboard/fonts for the static site
        page = page.replace('/_blob/' + blob, 'dashboard/fonts/sarabun-' + name + '.woff2')
    page = page.replace('<script src="htmltoimage.js">', '<script src="dashboard/htmltoimage.js">')
    page = page.replace('const nowTxt = () => {', 'const nowTxt = () => { if (window.__BUILT_HHMM) return window.__BUILT_HHMM;', 1)
    raw = {
        'builtHHMM': o.built.split(' ')[-1] + ' น.',
        'sources': {
            'post': sheet_rows(o.post),
            'tol': sheet_rows(o.tol),
            'targets': json.load(open(o.targets, encoding='utf-8'))['rows'],
            'device': json.load(open(o.device, encoding='utf-8'))['rows'],
        },
    }
    data = json.dumps(raw, ensure_ascii=False).replace('<', '\\u003c')
    shell = open(os.path.join(HERE, 'shell.html'), encoding='utf-8').read()
    out = shell.replace('__DATA__', data).replace('__BUILT__', o.built).replace('__DASHBOARD__', page)
    open(o.out, 'w', encoding='utf-8').write(out)
    print('wrote', o.out, len(out), 'bytes')


if __name__ == '__main__':
    main()
