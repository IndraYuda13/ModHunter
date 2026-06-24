# ModHunter

ModHunter is an AI-powered, hybrid crawler pipeline designed to automatically discover, evaluate, and extract modded APK download links from various web sources. It uses LLMs to parse and understand page structures, automatically deciding whether it can extract links via direct HTTP calls or if it needs to launch a full headless browser to handle JavaScript-rendered pages and click challenges.

## 🚀 Features

- **LLM-Guided Discovery:** Automatically generates Google dorks tailored to the target application.
- **Hybrid Crawling:** 
  - **Fast Lane (HTTP):** Uses `curl_cffi` for fast, TLS-impersonated HTTP requests.
  - **Deep Lane (Playwright):** Dynamically escalates to a full headless browser to render JavaScript, click buttons, and wait for countdowns when the LLM detects it's necessary.
- **AI HTML Analysis:** Trims noisy HTML elements and feeds the DOM structure into an LLM to accurately find actual download links without static XPath/CSS scraping rules that break easily.
- **Asynchronous Pipeline:** Utilizes Python's `asyncio` and `ThreadPoolExecutor` to process multiple domains concurrently.

## 🛠️ Installation

### Prerequisites

- Python 3.10+
- Valid OpenAI-compatible API key (default configured for local/custom endpoints)

### Quick Setup

Use the provided setup script to create a virtual environment and install all dependencies:

```bash
chmod +x setup.sh
./setup.sh
```

Alternatively, set it up manually:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## 🎮 Usage

You can run ModHunter directly using the provided wrapper script:

```bash
chmod +x run.sh
./run.sh "Spotify Premium"
```

Or run the Python script manually:

```bash
source venv/bin/activate
python3 modhunter.py "Subway Surfers"
```

## 🧠 How it Works

1. **Dorking:** Generates search queries based on the requested app.
2. **Search:** Executes the queries using a SearXNG instance (via OpenAI-compatible API) to gather target domains.
3. **HTTP Fast Pass:** Attempts to fetch each domain quickly. If it detects Cloudflare, CAPTCHAs, or a dynamic JS-heavy page, it flags it for the browser lane.
4. **LLM Decision Engine:** The cleaned HTML is sent to the LLM (`gemma` by default) which replies with a JSON action plan: `extract`, `click`, `need_js`, or `skip`.
5. **Playwright Execution:** If a button click or JS rendering is needed, the async Playwright worker takes over, executing the LLM's suggested actions (like clicking specific CSS selectors) until the direct download is found.
6. **Result Consolidation:** Verifies and prints the extracted mod APK download URLs.

## 📁 Repository Structure

- `modhunter.py` - Core pipeline and engine logic.
- `setup.sh` - Environment bootstrap script.
- `run.sh` - Execution wrapper.
- `requirements.txt` - Python dependencies.
- `scripts/` - Additional testing and utility scripts.

## ⚠️ Disclaimer

This tool is intended for educational, security research, and automation testing purposes. The user is responsible for ensuring their usage complies with the terms of service of the target websites.
