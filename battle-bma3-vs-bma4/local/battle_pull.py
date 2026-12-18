#!/usr/bin/env python3
"""Battle 3 Day: pull sales on this Mac, with no Claude usage.

Each run:
  1. Postpay and True Online: CSV export of the two Google Sheets.
  2. Device: TSM Daily Sale Report (Wire & Wireless, 18-20/12/2026), summed per shop/day/material.
  3. Builds battle-bma3-vs-bma4/index.html and pushes it to GitHub (the GitHub Pages web page).
  4. Writes the LINE summary to local/last_line.txt, copies it to the clipboard and shows a Mac notification.

Both sites are read through a separate Chrome profile kept in local/profile, signed in once with:
    python3 local/battle_pull.py --login
Then a normal run is:
    python3 local/battle_pull.py
"""
import argparse, csv, datetime as dt, io, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BATTLE = os.path.dirname(HERE)
REPO = os.path.dirname(BATTLE)
PROFILE = os.path.join(HERE, 'profile')
LOG = os.path.join(HERE, 'battle_pull.log')
BKK = dt.timezone(dt.timedelta(hours=7))

SHEETS = {
    'post': ('1fFn-bTNVjoU8ctyTKNqh4NXZaf9vFd2iMjnNnVzKl0U', '457438411'),   # 8 DAY
    'tol': ('13FqWqNdztO_2LZv_2pFyzsFS_r5PkpBmPnre-VlIbEI', '885407646'),    # Dashbroad 8day Ranking
}
TSM_HOME = 'http://tsm.true.th/TSM-Lite/index2.zul'
INV_PAGE = 'http://inv.true.th/inventory/?menu=re/reports&param=daily_sales&shop_code=80100805&queue_id=_&channel=INTRANET'


def log(msg):
    line = dt.datetime.now(BKK).strftime('%Y-%m-%d %H:%M:%S') + '  ' + msg
    print(line)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def notify(title, text):
    if sys.platform == 'darwin':
        subprocess.run(['osascript', '-e', 'display notification %s with title %s' % (json.dumps(text), json.dumps(title))])


def browser(p, headless):
    return p.chromium.launch_persistent_context(
        PROFILE, channel='chrome', headless=headless, viewport={'width': 1280, 'height': 900},
        ignore_default_args=['--enable-automation'], args=['--disable-blink-features=AutomationControlled'])


def login(p):
    ctx = browser(p, headless=False)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    try:
        pg.goto('https://docs.google.com/spreadsheets/d/%s/edit#gid=%s' % SHEETS['post'])
    except Exception as e:
        print('Google:', str(e).splitlines()[0])
    pg2 = ctx.new_page()
    print('\n>>> ในหน้าต่าง Chrome ที่เพิ่งเปิด:')
    print('>>> 1) แท็บแรก: ล็อกอิน Google จนเห็นหน้าชีต')
    print('>>> 2) แท็บที่สอง: พิมพ์ในช่องที่อยู่ด้านบนเองว่า  tsm.true.th/TSM-Lite/index2.zul  แล้วกด Enter')
    print('>>>    ถ้า Chrome ถามขออนุญาต (เช่น เข้าถึงอุปกรณ์ในเครือข่าย) ให้กด Allow แล้วล็อกอิน TSM จนเห็นเมนู')
    print('>>> 3) กลับมาที่หน้าต่างนี้แล้วกด Enter')
    input()
    ok = {}
    for name, url in (('TSM', INV_PAGE), ('Google', 'https://docs.google.com/spreadsheets/d/%s/export?format=csv&gid=%s' % SHEETS['post'])):
        try:
            if name == 'Google':
                r = ctx.request.get(url, timeout=60000); ok[name] = r.ok and not r.text().lstrip().startswith('<')
            else:
                pg2.goto(url, timeout=60000); ok[name] = 'inv.true.th' in pg2.url
        except Exception as e:
            ok[name] = False; print(name, 'ERR', str(e).splitlines()[0][:150])
    ctx.close()
    for k, v in ok.items():
        print('%s: %s' % (k, 'ใช้ได้' if v else 'ยังใช้ไม่ได้'))
    open(os.path.join(HERE, 'login_result.txt'), 'w').write(json.dumps(ok))
    if not all(ok.values()):
        raise SystemExit('ล็อกอินยังไม่ครบ')


def pull_sheet(ctx, key):
    sid, gid = SHEETS[key]
    url = 'https://docs.google.com/spreadsheets/d/%s/export?format=csv&gid=%s' % (sid, gid)
    for attempt in range(3):
        r = ctx.request.get(url, timeout=60000)
        text = r.text()
        if r.ok and not text.lstrip().startswith('<'):
            rows = list(csv.reader(io.StringIO(text)))
            return {'values': [r[:30] for r in rows[:100]]}
        time.sleep(20)
    raise RuntimeError('Google Sheets %s: HTTP %s (signed out? run with --login)' % (key, r.status))


def pull_tsm(ctx):
    js = open(os.path.join(BATTLE, 'scripts', 'tsm_aggregate.js'), encoding='utf-8').read()
    js = '\n'.join(l for l in js.splitlines() if not l.lstrip().startswith('//'))
    pg = ctx.new_page()
    try:
        pg.goto(TSM_HOME, timeout=60000)
        pg.goto(INV_PAGE, timeout=60000)
        if 'inv.true.th' not in pg.url:
            raise RuntimeError('TSM redirected to %s (signed out? run with --login)' % pg.url.split('?')[0])
        res = pg.evaluate(js)
        agg = pg.evaluate("window.__agg.join(';')")
        log('TSM ' + str(res))
        return agg
    finally:
        pg.close()


def line_text(ctx, page_path, day):
    pg = ctx.new_page()
    try:
        pg.goto('file://' + page_path)
        pg.wait_for_selector('.ltext')
        pg.select_option('#line-day', day)
        pg.wait_for_timeout(300)
        return pg.inner_text('.ltext')
    finally:
        pg.close()


def git(*args):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0')
    return subprocess.run(['git', '-C', REPO] + list(args), capture_output=True, text=True, env=env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--login', action='store_true', help='open Chrome to sign in to Google and TSM once')
    ap.add_argument('--no-push', action='store_true', help='build only, do not push to GitHub')
    ap.add_argument('--force', action='store_true', help='run even outside 18-20 Dec 2026')
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        if a.login:
            return login(p)
        now = dt.datetime.now(BKK)
        if not a.force and not (now.year == 2026 and now.month == 12 and 18 <= now.day <= 20):
            log('outside 18-20 Dec 2026, nothing to do')
            return
        built = now.strftime('%Y-%m-%d %H:%M')
        git('pull', '--rebase', '--autostash', 'origin', 'main')
        problems = []
        ctx = browser(p, headless=True)
        try:
            raw = os.path.join(BATTLE, 'site', 'raw')
            os.makedirs(raw, exist_ok=True)
            for key in ('post', 'tol'):
                try:
                    vals = pull_sheet(ctx, key)
                    json.dump(vals, open(os.path.join(raw, key + '_sheet.json'), 'w', encoding='utf-8'), ensure_ascii=False)
                except Exception as e:
                    problems.append(str(e)); log('ERROR ' + str(e))
            try:
                agg = pull_tsm(ctx)
                open(os.path.join(BATTLE, 'data', 'daily_sales_agg.txt'), 'w').write(agg)
                subprocess.run([sys.executable, os.path.join(BATTLE, 'scripts', 'device_build.py'),
                                os.path.join(BATTLE, 'data', 'daily_sales_agg.txt'), os.path.join(BATTLE, 'data', 'mat_device_map.json'),
                                os.path.join(BATTLE, 'data', 'device_sales.json'), built + ' (UTC+7)'], check=True, capture_output=True)
            except Exception as e:
                problems.append('Device: ' + str(e)); log('ERROR Device ' + str(e))
            missing = [k for k in ('post', 'tol') if not os.path.exists(os.path.join(raw, k + '_sheet.json'))]
            if missing:
                raise SystemExit('no sheet data for ' + ', '.join(missing))
            subprocess.run([sys.executable, os.path.join(BATTLE, 'site', 'build_site.py'),
                            '--post', os.path.join(raw, 'post_sheet.json'), '--tol', os.path.join(raw, 'tol_sheet.json'),
                            '--targets', os.path.join(BATTLE, 'data', 'targets.json'), '--device', os.path.join(BATTLE, 'data', 'device_sales.json'),
                            '--built', built], check=True, capture_output=True)
            day = str(now.day) if (now.day < 20 or now.hour < 21) else 'all'
            text = line_text(ctx, os.path.join(BATTLE, 'index.html'), day)
        finally:
            ctx.close()

    head = '🕑 รอบ %s น.' % now.strftime('%H:%M') + ('' if not problems else ' ⚠️ ' + ' / '.join(problems))
    out = head + '\n\n' + text
    open(os.path.join(HERE, 'last_line.txt'), 'w', encoding='utf-8').write(out)
    if sys.platform == 'darwin':
        subprocess.run(['pbcopy'], input=text.encode('utf-8'))
    log('built ' + built + (' with problems: ' + '; '.join(problems) if problems else ''))

    if not a.no_push:
        git('add', 'battle-bma3-vs-bma4/index.html', 'battle-bma3-vs-bma4/data/device_sales.json', 'battle-bma3-vs-bma4/data/daily_sales_agg.txt')
        c = git('commit', '-m', 'Battle pull ' + built)
        if c.returncode == 0:
            r = git('push', 'origin', 'HEAD:main')
            if r.returncode != 0:
                git('pull', '--rebase', 'origin', 'main'); r = git('push', 'origin', 'HEAD:main')
            log('push ' + ('ok' if r.returncode == 0 else 'FAILED ' + r.stderr.strip()[-200:]))
            if r.returncode != 0:
                problems.append('push GitHub ไม่สำเร็จ')
        else:
            log('nothing new to commit')
    notify('Battle BMA III vs IV', ('อัปเดตแล้ว ' if not problems else '⚠️ ') + now.strftime('%H:%M') + ' · ข้อความ LINE ถูกคัดลอกแล้ว')


if __name__ == '__main__':
    main()
