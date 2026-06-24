import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        # Start at direct download page
        url = "https://filecr.com/file-download/?id=156628443000"
        print(f"Going to {url}...")
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(10000) # wait for countdown or whatever
        
        print(f"Current URL: {page.url}")
        content = await page.content()
        with open("step2.html", "w") as f:
            f.write(content)
            
        await browser.close()

asyncio.run(main())
