# iPhone WK51 dashboard pipeline

Builds `../index.html` (served by GitHub Pages) from two exports:

- `daily_sales*.csv`: TSM-Lite › Sales › Sale Report › Daily Sale Report › Company "บริษัท ไวร์เออ แอนด์ ไวร์เลส จำกัด" › CSV
- `stock_balance_summary_by_product_report*.csv`: Inventory › Report › Stock Balance Summary By Product Report For Retail › CSV

```
python3 pipeline/build.py --sales daily_sales.csv \
  --stock stock_balance_summary_by_product_report.csv \
  --out index.html --line line.txt
```

`line.txt` is the WW summary for LINE (ranked by %ACH Day).

Static inputs (replace these when the week or master data changes):

| File | Source |
|---|---|
| `target_wk51.json` | Tactical Target WK51.xlsx (daily target per Area, Mon–Sun) |
| `shops_dec.json` | Dec26_iPhone_By_Shop_2026-12-15.csv (237 shops, Dec month targets, MTD base) |
| `iphone_master.json` | MAT_DATA.xlsx › MASTER, rows with CUSTOM_CATEGORY = APPLE IPHONE |
| `head.part`, `body.part`, `script.part` | Page template |

Only APPLE IPHONE · FOR SALES items count (no DEMO, SEED or 2nd hand). Credit notes are ignored.
A code missing from the master is classified from its description and listed in the build output.

`models.html` (📱 สรุปรายรุ่น 26–27 Dec, from `battle_dec26.json` days): Target / Actual / %ACH / Last Week / %WoW per model column. Model target = Battle total per day × last week's same-weekday WW model mix (largest remainder); per Area = Area battle target × the same mix. Template: `models.part`.
