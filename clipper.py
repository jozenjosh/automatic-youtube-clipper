import os
import re
import json
import subprocess
from pathlib import Path

import yt_dlp
import whisper

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# SETTINGS
SOURCE_CHANNEL = "@MrBeast"
START_INDEX = int(os.getenv("START_INDEX", "1"))
MAX_VIDEOS = int(os.getenv("MAX_VIDEOS", "1"))
CLIPS_PER_VIDEO = 5

DOWNLOADS = Path("downloads")
DOWNLOADS.mkdir(exist_ok=True)

# GOOGLE YOUTUBE AUTHENTICATION
credentials = Credentials(
    token=None,
    refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["GOOGLE_CLIENT_ID"],
    client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
    scopes=["https://www.googleapis.com/auth/youtube.upload"]
)

youtube = build("youtube", "v3", credentials=credentials)

print("Loading Whisper speech recognition...")
model = whisper.load_model("base")


def get_videos():
    channel_url = f"https://www.youtube.com/{SOURCE_CHANNEL}/videos"

    options = {
        "extract_flat": True,
        "quiet": True,
        "ignoreerrors": True
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(channel_url, download=False)

    entries = info.get("entries", [])

    videos = [
        entry for entry in entries
        if entry and entry.get("id")
    ]

    start = START_INDEX - 1

    return videos[start:start + MAX_VIDEOS]


def download_video(video_id):
    url = f"https://www.youtube.com/watch?v={video_id}"

    options = {
        "format": "best[ext=mp4]/best",
        "outtmpl": str(DOWNLOADS / f"{video_id}.%(ext)s"),
        "merge_output_format": "mp4",
        "quiet": True
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = Path(ydl.prepare_filename(info))

    mp4_file = filename.with_suffix(".mp4")

    if mp4_file.exists():
        return mp4_file

    if filename.exists():
        return filename

    raise FileNotFoundError("Downloaded video not found")


def create_clips(video_file, video_id):
    print("Transcribing video...")

    result = model.transcribe(str(video_file))
    segments = result["segments"]

    duration = result["segments"][-1]["end"]

    candidates = []

    for segment in segments:
        start = max(0, segment["start"] - 10)
        end = min(duration, start + 45)

        if end - start >= 20:
            text = segment["text"].strip()

            candidates.append({
                "start": start,
                "end": end,
                "text": text
            })

    candidates = candidates[:CLIPS_PER_VIDEO]

    created = []

    for number, clip in enumerate(candidates, 1):
        output = DOWNLOADS / f"{video_id}_clip_{number}.mp4"

        command = [
            "ffmpeg",
            "-y",
            "-ss", str(clip["start"]),
            "-i", str(video_file),
            "-t", str(clip["end"] - clip["start"]),
            "-vf",
            "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-c:a", "aac",
            "-b:a", "128k",
            str(output)
        ]

        subprocess.run(command, check=True)

        created.append(output)

    return created


def upload_private(video_file):
    title = video_file.stem.replace("_", " ")

    body = {
        "snippet": {
            "title": title[:100],
            "description": "Automatically created video clip.",
            "categoryId": "22"
        },
        "status": {
            "privacyStatus": "private"
        }
    }

    media = MediaFileUpload(
        str(video_file),
        mimetype="video/mp4",
        resumable=True
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media
    )

    response = request.execute()

    print("Uploaded privately:", response["id"])


def main():
    videos = get_videos()

    if not videos:
        print("No videos found in this batch.")
        return

    for video in videos:
        video_id = video["id"]

        print("Processing:", video_id)

        video_file = download_video(video_id)

        clips = create_clips(video_file, video_id)

        for clip in clips:
            upload_private(clip)

    print("BATCH COMPLETE!")


if __name__ == "__main__":
    main()
