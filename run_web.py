#!/usr/bin/env python3
"""
Simple startup script for NovelToScript AI
"""
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from noveltoscript.web.server import run_server

if __name__ == "__main__":
    # Set DeepSeek API key
    os.environ["DEEPSEEK_API_KEY"] = "sk-3d02a334c06845f1a90ccc9b7dceb94b"
    print("Starting NovelToScript AI web server...")
    print("Open http://localhost:9018 in your browser")
    run_server(host="0.0.0.0", port=7777)
