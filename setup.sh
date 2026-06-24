#!/bin/bash
cd /mnt/modhunter
python3 -m venv venv
source venv/bin/activate
pip install curl_cffi beautifulsoup4 playwright openai
playwright install chromium
