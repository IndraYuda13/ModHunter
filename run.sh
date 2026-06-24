#!/bin/bash
cd /mnt/modhunter
source venv/bin/activate
python3 modhunter.py "$@"
