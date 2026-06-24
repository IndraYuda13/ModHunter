import os
import json
import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from curl_cffi import requests
from playwright.async_api import async_playwright

# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------
OPENAI_API_KEY = "sk-68b631cc8464b3ed-tbnd2g-cc2ff8e3"
OPENAI_ENDPOINT = "https://9router.indrayuda.my.id/v1"
MODEL_NAME = "gemma"
MAX_HTTP_THREADS = 15
MAX_BROWSER_CONTEXTS = 3

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# ---------------------------------------------------------
# CORE COMPONENTS
# ---------------------------------------------------------

def clean_html_for_ai(raw_html: str) -> str:
    """Membersihkan HTML dari elemen tidak berguna untuk menghemat token LLM."""
    soup = BeautifulSoup(raw_html, "html.parser")
    for element in soup(["script", "style", "svg", "noscript", "iframe", "header", "footer", "nav"]):
        element.decompose()

    for tag in soup.find_all(True):
        allowed_attrs = ['href', 'type', 'name', 'value', 'placeholder', 'id', 'class']
        attrs = dict(tag.attrs)
        tag.attrs = {k: v for k, v in attrs.items() if k in allowed_attrs}

    return str(soup.prettify())

def llm_chat_completion(prompt: str) -> dict:
    url = f"{OPENAI_ENDPOINT}/chat/completions"
    payload = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False
    }
        
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {OPENAI_API_KEY}"
    }
    
    response = requests.post(url, json=payload, headers=headers, impersonate="chrome110", timeout=60)
    response.raise_for_status()
    data = response.json()
    content = data["choices"][0]["message"]["content"]
    
    if content.startswith("```json"):
        content = content[7:-3]
    elif content.startswith("```"):
        content = content[3:-3]
        
    return json.loads(content.strip())

def generate_dorks(app_name: str) -> list[str]:
    """Menggunakan LLM untuk menghasilkan search query yang spesifik mencari Mod APK."""
    logger.info(f"Generating dorks for: {app_name}")
    prompt = f"""Generate 3 effective Google dork/search queries to find Mod APK for '{app_name}'.
The goal is to find direct download sites, crack forums, or mod hosting platforms.
Output ONLY a JSON object containing a list of strings under the key "queries". Do not wrap it in markdown block. Just the raw JSON object."""
    
    try:
        queries_dict = llm_chat_completion(prompt)
        if "queries" in queries_dict:
            return queries_dict["queries"]
        for v in queries_dict.values():
            if isinstance(v, list):
                return v
        return [f"{app_name} mod apk download", f"{app_name} premium crack apk"]
    except Exception as e:
        logger.error(f"Error generating dorks: {e}")
        return [f"{app_name} mod apk download", f"{app_name} premium crack apk"]

def search_web(query: str) -> list[str]:
    """Mencari URL menggunakan Searxng melalui API OpenAI Compatible."""
    logger.info(f"Searching web for: {query}")
    try:
        url = f"{OPENAI_ENDPOINT}/search"
        payload = {
            "model": "searxng",
            "query": query,
            "search_type": "web",
            "max_results": 10
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {OPENAI_API_KEY}"
        }
        
        response = requests.post(url, json=payload, headers=headers, impersonate="chrome110", timeout=30)
        response.raise_for_status()
        data = response.json()
        
        urls = []
        if isinstance(data, dict) and "results" in data:
             for r in data["results"]:
                 if "url" in r:
                     urls.append(r["url"])
        return urls
    except Exception as e:
        logger.error(f"Web search error for '{query}': {e}")
        return []

def deduplicate_urls(urls: list[str]) -> list[str]:
    """Menyaring URL agar tidak ada duplikasi domain utama."""
    seen_domains = set()
    unique_urls = []
    for url in urls:
        try:
            domain = urlparse(url).netloc
            if domain and domain not in seen_domains:
                seen_domains.add(domain)
                unique_urls.append(url)
        except Exception:
            continue
    return unique_urls

def analyze_page_with_llm(html_content: str, source_url: str) -> dict:
    """Menganalisis HTML untuk menentukan tindakan selanjutnya."""
    prompt = f"""You are a Mod APK extractor bot.
Analyze this HTML content from {source_url}.
Determine if we can extract the mod download link, need to click a button, need JS rendering, or skip.

If the action is 'click', you MUST provide a valid CSS selector for the download button in 'target_selector' (e.g., '#download-btn', '.btn-download', 'a[href*="download"]').
If the action is 'extract', provide the actual APK download URL.

You MUST respond with exactly this JSON format. Do not wrap in markdown block. Just the raw JSON object.
{{
  "status": "success",
  "data": {{
    "action": "extract" | "click" | "need_js" | "skip",
    "target_selector": "CSS selector to click, or empty",
    "is_direct_download": true/false,
    "extracted_data": {{
      "app_name": "name found",
      "version": "version found",
      "download_url": "url found",
      "password": "***"
    }},
    "reason": "Why you made this choice"
  }}
}}

HTML Snippet:
{html_content[:30000]}
"""
    try:
        return llm_chat_completion(prompt)
    except Exception as e:
        logger.error(f"LLM Analysis error for {source_url}: {e}")
        return {"status": "error", "data": {"action": "skip", "reason": str(e)}}


# ---------------------------------------------------------
# PIPELINE ENGINES
# ---------------------------------------------------------

class ModHunterPipeline:
    def __init__(self):
        self.results = []
        self.pw_queue = asyncio.Queue()
        self.pw_semaphore = asyncio.Semaphore(MAX_BROWSER_CONTEXTS)
    
    def http_worker(self, url: str):
        """Worker sinkron untuk fetch HTTP cepat via curl_cffi."""
        logger.info(f"[HTTP] Fetching {url}")
        try:
            response = requests.get(url, impersonate="chrome110", timeout=15)
            if response.status_code in [403, 503] or "Just a moment" in response.text or "Cloudflare" in response.text:
                 logger.info(f"[HTTP] Blocked or needs JS: {url}")
                 return {"type": "need_js", "url": url}

            clean_html = clean_html_for_ai(response.text)
            decision = analyze_page_with_llm(clean_html, url)
            
            action = decision.get("data", {}).get("action", "skip")
            logger.info(f"[HTTP] Decision for {url}: {action}")
            
            if action == "need_js":
                return {"type": "need_js", "url": url}
            elif action == "extract":
                extracted = decision.get("data", {}).get("extracted_data", {})
                extracted["source_domain"] = urlparse(url).netloc
                extracted["status"] = "Verified"
                self.results.append(extracted)
                return {"type": "done"}
            elif action == "click":
                 # Lempar ke playwright untuk proses click
                 return {"type": "need_js", "url": url}
            else:
                 return {"type": "skipped"}
                 
        except Exception as e:
            logger.error(f"[HTTP] Failed {url}: {e}")
            return {"type": "error"}

    async def playwright_worker(self, browser):
        """Worker asinkron untuk memproses antrean halaman yang butuh JavaScript/Klik."""
        while True:
            try:
                url = await self.pw_queue.get()
                async with self.pw_semaphore:
                    logger.info(f"[PW] Starting JS Context for {url}")
                    context = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
                    page = await context.new_page()
                    try:
                        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        await page.wait_for_timeout(5000) 
                        
                        max_steps = 3
                        step = 0
                        
                        while step < max_steps:
                            html_content = await page.content()
                            clean_html = clean_html_for_ai(html_content)
                            decision = analyze_page_with_llm(clean_html, page.url)
                            
                            action = decision.get("data", {}).get("action", "skip")
                            logger.info(f"[PW] Decision for {page.url} (step {step+1}/{max_steps}): {action}")
                            
                            if action == "extract":
                                extracted = decision.get("data", {}).get("extracted_data", {})
                                extracted["source_domain"] = urlparse(url).netloc
                                extracted["status"] = "Verified"
                                self.results.append(extracted)
                                break
                            
                            elif action == "click":
                                selector = decision.get("data", {}).get("target_selector", "")
                                if selector:
                                    logger.info(f"[PW] Clicking selector: {selector} on {page.url}")
                                    try:
                                        # Klik elemennya
                                        await page.click(selector, timeout=10000)
                                        # Tunggu navigasi atau loading setelah klik
                                        await page.wait_for_timeout(7000)
                                    except Exception as e:
                                        logger.error(f"[PW] Click failed for selector '{selector}': {e}")
                                        break
                                else:
                                    logger.warning(f"[PW] Action 'click' but no valid selector provided by AI.")
                                    break
                                    
                            elif action == "need_js":
                                # Jika masih butuh JS, tunggu sebentar lagi (misal countdown timer)
                                logger.info(f"[PW] Waiting more time for JS execution...")
                                await page.wait_for_timeout(7000)
                                
                            else:
                                # action == "skip" atau error
                                break
                                
                            step += 1
                            
                    except Exception as e:
                        logger.error(f"[PW] Failed processing {url}: {e}")
                    finally:
                        await context.close()
                
                self.pw_queue.task_done()
            except asyncio.CancelledError:
                break

    async def run(self, app_name: str):
        print(f"\n🚀 Starting ModHunter-Agent for: {app_name}")
        
        # 1. Generate Dorks
        queries = generate_dorks(app_name)
        print(f"\n🔍 Generated Queries: {queries}")
        
        # 2. Search & Deduplicate
        all_urls = []
        for q in queries:
            all_urls.extend(search_web(q))
        
        unique_urls = deduplicate_urls(all_urls)
        unique_urls = unique_urls[:20]
        print(f"\n🌐 Found {len(unique_urls)} unique domains to process.")
        for u in unique_urls:
            print(f"   - {u}")
            
        print("\n⚙️ Starting Hybrid Crawler Pipeline...")
        
        loop = asyncio.get_running_loop()
        pw_tasks = []
        
        with ThreadPoolExecutor(max_workers=MAX_HTTP_THREADS) as pool:
            futures = [loop.run_in_executor(pool, self.http_worker, url) for url in unique_urls]
            
            for future in asyncio.as_completed(futures):
                result = await future
                if result and result.get("type") == "need_js":
                    await self.pw_queue.put(result.get("url"))
                    
        if not self.pw_queue.empty():
            print(f"\n🛡️ {self.pw_queue.qsize()} URLs need JavaScript rendering. Booting Playwright...")
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                
                workers = [asyncio.create_task(self.playwright_worker(browser)) for _ in range(MAX_BROWSER_CONTEXTS)]
                
                await self.pw_queue.join()
                
                for w in workers:
                    w.cancel()
                    
                await browser.close()
        
        print("\n✅ Extraction Complete! Final Results:")
        print(json.dumps(self.results, indent=2))

if __name__ == "__main__":
    import sys
    app_input = "Spotify Premium"
    if len(sys.argv) > 1:
        app_input = " ".join(sys.argv[1:])
        
    pipeline = ModHunterPipeline()
    asyncio.run(pipeline.run(app_input))

