#!/usr/bin/env python3
"""Print the LINE summary text of the built page (index.html) for one day.
Usage: python3 scripts/line_text.py index.html 18|19|20|21|all
Needs playwright and a Chrome/Chromium binary (CHROME env var, default /usr/bin/google-chrome)."""
import asyncio, os, sys
from playwright.async_api import async_playwright


async def main(page_path, day):
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--no-sandbox'])
        pg = await b.new_page()
        await pg.goto('file://' + os.path.abspath(page_path))
        await pg.wait_for_selector('.ltext')
        await pg.select_option('#line-day', day)
        await pg.wait_for_timeout(300)
        print(await pg.inner_text('.ltext'))
        await b.close()

asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'all'))
