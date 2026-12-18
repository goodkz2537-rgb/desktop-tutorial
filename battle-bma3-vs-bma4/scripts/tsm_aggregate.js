// Run in the browser tab open on http://inv.true.th/inventory/?menu=re/reports&param=daily_sales&... (signed in to TSM).
// Downloads the Daily Sale Report CSV (company 1003 Wire & Wireless, 18-20/12/2026) with the page's own session
// and sums QTY per shop / day / material / status for the 17 battle shops. No names or serials leave the page.
// Result: window.__agg (array of "SHOP4 DAY MATERIAL STATUS QTY"). Read it back with window.__agg.join(';'),
// in slices of 40 if the tool cuts long output.
(async () => {
  const u = '/report/report/report.aspx?report=daily_sales&company=1003&company_name=' + encodeURIComponent('บริษัท ไวร์เออ แอนด์ ไวร์เลส จำกัด') +
    '&shop=All&shop_name=&sale=All&receipt=All&cashier=All&date_from=18/12/2026&date_to=20/12/2026&user=Thanph2&csv=1';
  const r = await fetch(u, {credentials: 'include'});
  const buf = await r.arrayBuffer();
  let t = new TextDecoder('utf-8').decode(buf);
  if (t.includes('\ufffd')) t = new TextDecoder('windows-874').decode(buf);
  const shops = new Set(['80100925', '80101706', '80101340', '80101707', '80101708', '80101341', '80101123', '80101350', '80101066', '80101418', '80101632', '80100805', '80101070', '80101709', '80101296', '80101071', '80100481']);
  function parse(t) { const rows = []; let r = [], f = '', q = false; for (let i = 0; i < t.length; i++) { const c = t[i]; if (q) { if (c == '"') { if (t[i + 1] == '"') { f += '"'; i++; } else q = false; } else f += c; } else { if (c == '"') q = true; else if (c == ',') { r.push(f); f = ''; } else if (c == '\n') { r.push(f.replace(/\r$/, '')); rows.push(r); r = []; f = ''; } else f += c; } } if (f || r.length) { r.push(f); rows.push(r); } return rows; }
  const R = parse(t); const H = R[0]; const ix = (n) => H.indexOf(n);
  if (ix('SHOP_CODE') < 0) throw new Error('CSV header not found (signed out of TSM?) status ' + r.status);
  const agg = {}; let all = 0;
  for (const row of R.slice(1)) {
    if (row.length < H.length) continue; all++;
    const s = row[ix('SHOP_CODE')]; if (!shops.has(s)) continue;
    const d = (row[ix('BILL_DATE')] || row[ix('ORDER_DATE')]).split(' ')[0].split('/')[1];
    const k = [s.slice(-4), d, row[ix('PRODUCT_CODE')], row[ix('ORDER_STATUS')][0] + row[ix('BILL_STATUS')] + (row[ix('BILL_CREDIT_NO')] ? 'C' : '')].join(' ');
    agg[k] = (agg[k] || 0) + (+row[ix('QTY')] || 0);
  }
  window.__agg = Object.entries(agg).map(([k, v]) => k + ' ' + v);
  return 'status ' + r.status + ' rows ' + all + ' entries ' + window.__agg.length;
})()
