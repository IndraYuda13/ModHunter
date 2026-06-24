import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 720}
        )
        page = await context.new_page()
        
        url = "https://filecr.com/android-games/download-sudoku-com-classic-sudoku-mod/"
        print(f"[1] Navigating to: {url}")
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        
        print("[2] Clicking first download link...")
        await page.click(".btn-primary_dark.full", timeout=10000)
        
        print("[3] Waiting 10s...")
        await page.wait_for_timeout(10000)
        print(f"Current page URL: {page.url}")
        
        # Save page for inspection
        content = await page.content()
        with open("filecr_download_page.html", "w") as f:
            f.write(content)
            
        await context.close()
        await browser.close()

asyncio.run(main())
