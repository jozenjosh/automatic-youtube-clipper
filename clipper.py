import os
import yt_dlp

CHANNEL_URL = os.getenv("CHANNEL_URL")

if not CHANNEL_URL:
    raise ValueError("CHANNEL_URL is missing")

output_folder = "clips"
os.makedirs(output_folder, exist_ok=True)

options = {
    "format": "best",
    "outtmpl": "downloads/%(title)s.%(ext)s",
    "playlistend": 1,
    "noplaylist": False,
}

os.makedirs("downloads", exist_ok=True)

with yt_dlp.YoutubeDL(options) as downloader:
    downloader.download([CHANNEL_URL])

print("Video retrieved successfully!")
print("Next step: automatic clipping.")
