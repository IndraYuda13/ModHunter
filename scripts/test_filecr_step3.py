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
        
        # Go to file-download page
        url = "https://filecr.com/file-download/?id=156628443000"
        print(f"[1] Navigating to: {url}")
        
        # Intercept requests to see what it actually redirects to
        redirects = []
        page.on("request", lambda request: print(f"-> Request: {request.url} ({request.resource_type})"))
        page.on("response", lambda response: print(f"<- Response: {response.url} ({response.status})"))
        
        await page.goto(url, wait_until="load")
        
        print("[2] Waiting 15 seconds for countdown / redirect...")
        await page.wait_for_timeout(15000)
        
        print(f"Final Page URL: {page.url}")
        
        # Let's find any button with sh_download-btn or similar
        content = await page.content()
        with open("step3.html", "w") as f:
            f.write(content)
            
        # Click the download button if it's there
        try:
            # Let's see if we have #download-btn on the page
            if await page.query_selector("#download-btn"):
                print("Found #download-btn! Clicking it...")
                # We need to listen to popup or navigation
                async with page.expect_navigation(timeout=15000) as navigation:
                    await page.click("#download-btn")
                print(f"URL after clicking #download-btn: {page.url}")
        except Exception as e:
            print(f"Error clicking #download-btn: {e}")
            
        await page.wait_for_timeout(5000)
        print(f"End URL: {page.url}")
        
        await context.close()
        await browser.close()

asyncio.run(main())
