# -*- coding: utf-8 -*-
"""
NOVA Zoom Live Subtitles Dedicated Server.
Runs on port 7788 for real-time speech-to-subtitle capture and Zoom CC injection.
Accessible via LAN (http://192.168.85.108:7788/zoom-subtitles) or localhost.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from server.routes import zoom_subtitles
import uvicorn

app = FastAPI(title="NOVA Zoom Live Subtitle Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

zoom_subtitles.register(app)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=7788)
    parser.add_argument("--host", type=str, default="0.0.0.0")
    args = parser.parse_args()
    print(f"Starting Zoom Subtitle Server on http://{args.host}:{args.port}/zoom-subtitles")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
