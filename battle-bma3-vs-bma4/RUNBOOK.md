# Scheduled sales pull (Battle 3 Day, 18–21 Dec 2026)

Run at 12:00, 14:00, 16:00, 18:00, 20:00 and 21:00 Bangkok time. Work from the `battle-bma3-vs-bma4/` folder of a clone of `goodkz2537-rgb/desktop-tutorial`. All times are Asia/Bangkok. `ROUND` below is this run's time, such as `2026-12-18 14:00`.

## 1. Postpay and True Online (Google Sheets connector, read only)

Run `get_values` on these two ranges and save each whole answer (`{"range", "values"}`) as JSON:

| Save as | Spreadsheet id | Range |
|---|---|---|
| `site/raw/post_sheet.json` | `1fFn-bTNVjoU8ctyTKNqh4NXZaf9vFd2iMjnNnVzKl0U` | `'8 DAY'!A1:AE100` |
| `site/raw/tol_sheet.json` | `13FqWqNdztO_2LZv_2pFyzsFS_r5PkpBmPnre-VlIbEI` | `'Dashbroad 8day Ranking'!A1:AE100` |

If Google answers "service unavailable", wait a minute and try once more.

## 2. Device (TSM, through the user's own Chrome: Claude in Chrome)

1. Open a new tab at `http://inv.true.th/inventory/?menu=re/reports&param=daily_sales&shop_code=80100805&queue_id=_&channel=INTRANET`. The user's Chrome is already signed in to TSM.
2. Run the code in `scripts/tsm_aggregate.js` in that tab with the JavaScript tool. It reads the report with the page's session and returns a count line.
3. Read `window.__agg.join(';')` back. If the tool cuts it short, read `window.__agg.slice(0,40).join(';')`, then `.slice(40,80)`, and so on. Check that the number of entries read equals the count.
4. Save the joined text to `data/daily_sales_agg.txt`, then run:
   `python3 -I scripts/device_build.py data/daily_sales_agg.txt data/mat_device_map.json data/device_sales.json "ROUND (UTC+7)"`
5. Close the tab.

If TSM is not signed in, the tab does not load, or the code throws, keep the previous `data/device_sales.json`. Say in the report that Device is from the earlier pull. Never type a password or try to sign in.

## 3. Claude dashboard (artifact `5912938c-8c71-40bd-98b1-09d6c370aaa3`)

Only Device needs updating here. Postpay and True Online are live queries.

1. `upload_asset` `data/device_sales.json`, named `device_sales.json`.
2. `db_get` `datasets/device` for its version.
3. `db_write` an `update` with that `ifVersion`:
   `{"source": {"url": "<new /_blob/... url>"}, "updated": {"at": "<now, ISO with Z>", "by": "Claude"}}`

## 4. GitHub Pages copy

```
python3 site/build_site.py --post site/raw/post_sheet.json --tol site/raw/tol_sheet.json \
    --targets data/targets.json --device data/device_sales.json --built "ROUND"
git add index.html data/device_sales.json data/daily_sales_agg.txt
git commit -m "Battle pull ROUND"
git -c push.negotiate=true push origin HEAD:main
```

Commit straight to `main`; the user asked for that. If the push is rejected because `main` moved, fetch (`git fetch --depth=5 origin main`), rebase onto it and push again. Only files in this folder change.

## 5. Report

Print the LINE text with `python3 scripts/line_text.py index.html DAY`. `DAY` is today's date (18, 19, 20 or 21), or `all` at the 21:00 run on the 21st. Send it to the user with `SendUserMessage`, with one line on top saying which sources updated and which, if any, failed.
