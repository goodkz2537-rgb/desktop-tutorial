# Battle 3 Day: BMA III vs BMA IV

Dashboard for the Fri–Sun 18–20 Dec 2026 battle between BMA III - North East and BMA IV - South East, across three products: Postpay, True Online and Device.

- Web page (GitHub Pages, a snapshot rebuilt on each update): https://goodkz2537-rgb.github.io/desktop-tutorial/battle-bma3-vs-bma4/
- Live dashboard (Claude artifact): https://claude.ai/artifact/BzwqahMZE8nP2VU3hHKx5p

## Update the web page

1. Pull `'8 DAY'!A1:AD100` and `'Dashbroad 8day Ranking'!A1:AD100` from the two Google Sheets into `site/raw/post_sheet.json` and `site/raw/tol_sheet.json`. `site/raw/` is not committed.
2. Rebuild `data/device_sales.json` with `scripts/device_build.py` (see below).
3. Build the page, then commit and push:

```
python3 site/build_site.py --post site/raw/post_sheet.json --tol site/raw/tol_sheet.json \
    --targets data/targets.json --device data/device_sales.json --built "2026-12-18 13:50"
```

`index.html` is `dashboard/index.html` run through a small stand-in for the Claude dashboard runtime (`site/shell.html`), with the data written into the page. Only the BMA III and BMA IV shop rows are kept. d3 7.9.0 and the Sarabun font (OFL) are in `dashboard/`.

## Folders

| Path | What it is |
|---|---|
| `dashboard/index.html` | The dashboard page (HTML, CSS, JS). It runs inside a Claude Data artifact and uses its `dash` API (`dash.data`, `dash.calc`, `dash.draw`), so it does not open as a standalone web page. |
| `dashboard/datasets.json` | Where each number comes from: the two Google Sheets queries, the targets file and the Device sales file. |
| `dashboard/htmltoimage.js` | [html-to-image](https://github.com/bubkoo/html-to-image) 1.11.13 (MIT), used by the "save picture for LINE" button. |
| `data/Target_Post_Tol_Dev_3_Day_Fri-Sun.xlsx` | Original target workbook. |
| `data/targets.json` | Per-shop 3-day targets taken from the workbook. |
| `data/daily_sales_agg.txt` | Latest TSM daily_sales export, summed per shop, day and material code (no staff names or serials). |
| `data/mat_device_map.json` | Material codes of MAT_DATA (sheet MASTER) whose CUSTOM_CATEGORY is APPLE IPHONE, INTER BRAND or APPLE IPAD. |
| `RUNBOOK.md` | Steps of the scheduled pull at 12/14/16/18/20/21:00. |
| `data/device_sales.json` | iPhone and Interbrand units per shop and day, built from the file above. |
| `scripts/device_build.py` | Builds `device_sales.json` from the daily_sales summary and MAT_DATA. |

## Data sources

- **Postpay:** Google Sheet "POSTPAID 101 By Shop DEC '26", sheet `8 DAY`, day columns 18, 19 and 20.
- **True Online:** Google Sheet "Register True Online By Shop DEC 2026", sheet `Dashbroad 8day Ranking`, day columns 18, 19 and 20.
- **Device:** TSM daily_sales report (company 1003 Wire & Wireless, 18–20/12/2026). Units are classified with MAT_DATA, sheet MASTER, column `CUSTOM_CATEGORY`:
  - `APPLE IPHONE` counts as iPhone.
  - `INTER BRAND` counts as Interbrand, tablets included.
  - `APPLE IPAD` counts as iPad. It has its own column and counts toward Device Actual and %Ach (user's call, 18 Dec). The target stays iPhone + Interbrand, because the target workbook has no iPad target.
  - Everything else is left out: SIM cards, accessories, gadgets and premium items.
- **Targets:**
  - **Postpay:** Target/day × 3. The workbook's "TARGET FRI-SUN" column holds the 7-day figure.
  - **True Online:** the workbook's "TARGET FRI-SUN (3 DAY)" column.
  - **Device:** the workbook's iPhone and Interbrand "Target 3 Day" columns.

## Scoring

- **%Ach:** Actual ÷ 3-day target.
- **Product winner:** the area with the higher %Ach.
- **Overall score:** the average %Ach of the products that have sales data.
- **Top / Bottom 3 shops:** ranked by %Ach among shops that have a target. When %Ach is tied, the shop with the larger target ranks lower, then by shop name.

## Rebuild Device sales

```
python3 scripts/device_build.py data/daily_sales_agg.txt data/mat_device_map.json data/device_sales.json "2026-12-18 13:41 (UTC+7)"
```

A MAT_DATA .xlsx can be given instead of the map (needs `pip install python-calamine`).
