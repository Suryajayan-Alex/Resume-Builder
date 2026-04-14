#!/bin/bash
echo "Starting ATS Resume Builder..."
python3 -m pip install -r requirements.txt --quiet
python3 main.py
