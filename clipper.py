import os
import re
import yt_dlp

CHANNEL_URL = os.getenv("CHANNEL_URL")
VIDEO_URL = os.getenv("VIDEO_URL")

os.makedirs("downloads", exist_ok=True)

target = VIDEO_URL or CHANNEL_URL

if not target:
    raise ValueError("Please provide a YouTube channel or video URL")

options = {
    "format": "best",
    "outtmpl": "downloads/%(title).80s.%(ext)s",
    "playlistend": 1,
    "noplaylist": True,
    "ignoreerrors": True,
}

with yt_dlp.YoutubeDL(options) as downloader:
    downloader.download([target])

print("Video processing completed.")
