import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        url = "https://filecr.com/android-games/download-sudoku-com-classic-sudoku-mod/"
        print(f"Going to {url}...")
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        
        # Click download
        print(f"Clicking first button .btn-primary_dark.full...")
        await page.click(".btn-primary_dark.full")
        await page.wait_for_timeout(10000)
        
        print(f"Current URL: {page.url}")
        content = await page.content()
        with open("step1.html", "w") as f:
            f.write(content)
            
        await browser.close()

asyncio.run(main())
