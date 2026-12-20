import os
import re
import json
import requests
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import whisper

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# SETTINGS
SEARCH_TERM = os.getenv("SEARCH_TERM", "nature")
MAX_VIDEOS = int(os.getenv("MAX_VIDEOS", "1"))
CLIPS_PER_VIDEO = 5

DOWNLOADS = Path("downloads")
DOWNLOADS.mkdir(exist_ok=True)

API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {
    "User-Agent": "AutomaticYouTubeClipper/1.0 (educational project)"
}

# YOUTUBE AUTHENTICATION
credentials = Credentials(
    token=None,
    refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["GOOGLE_CLIENT_ID"],
    client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
    scopes=["https://www.googleapis.com/auth/youtube.upload"]
)

youtube = build("youtube", "v3", credentials=credentials)

print("Loading Whisper...")
model = whisper.load_model("base")


def search_videos():
    params = {
        "action": "query",
        "list": "search",
        "srsearch": f"filemime:video {SEARCH_TERM}",
        "srnamespace": 6,
        "srlimit": MAX_VIDEOS,
        "format": "json"
    }

    response = requests.get(API, params=params, headers=HEADERS, timeout=60)
    response.raise_for_status()

    print("Wikimedia response:", response.text[:1000])
    results = response.json()["query"]["search"]
    videos = []

    valid_licenses = [
        "cc0",
        "cc0 1.0",
        "cc by 4.0",
        "cc by 3.0",
        "cc by-sa 4.0",
        "cc by-sa 3.0",
        "public domain"
    ]

    for result in results:
        title = result["title"]

        params = {
            "action": "query",
            "titles": title,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "format": "json"
        }

        data = requests.get(API, params=params, headers=HEADERS, timeout=60)
        data.raise_for_status()

        pages = data.json()["query"]["pages"]

        for page in pages.values():
            info = page.get("imageinfo", [{}])[0]
            metadata = info.get("extmetadata", {})

            license_name = metadata.get(
                "LicenseShortName", {}
            ).get("value", "")
            print("Checking licence:", title, "|", license_name)

            license_clean = license_name.strip().lower()

                        if license_clean not in valid_licenses:
                continue

            url = info.get("url", "")
            print("VIDEO URL:", url)

            extension = Path(urlparse(url).path).suffix.lower()

            if extension not in (".mp4", ".webm", ".ogv", ".mov"):
                continue

            videos.append({
                "title": title,
                "url": url,
                "license": license_name,
                "artist": metadata.get(
                    "Artist", {}
                ).get("value", "Unknown"),
                "credit": metadata.get(
                    "Credit", {}
                ).get("value", "")
            })

    return videos

import os
import requests
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import whisper

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# SETTINGS
SEARCH_TERM = os.getenv("SEARCH_TERM", "nature")
MAX_VIDEOS = int(os.getenv("MAX_VIDEOS", "1"))
CLIPS_PER_VIDEO = 5

DOWNLOADS = Path("downloads")
DOWNLOADS.mkdir(exist_ok=True)

API = "https://commons.wikimedia.org/w/api.php"

HEADERS = {
    "User-Agent": "AutomaticYouTubeClipper/1.0"
}

# YOUTUBE AUTHENTICATION
credentials = Credentials(
    token=None,
    refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["GOOGLE_CLIENT_ID"],
    client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
    scopes=["https://www.googleapis.com/auth/youtube.upload"]
)

youtube = build("youtube", "v3", credentials=credentials)

print("Loading Whisper...")
model = whisper.load_model("base")


def search_videos():

    params = {
        "action": "query",
        "list": "search",
        "srsearch": f"filemime:video {SEARCH_TERM}",
        "srnamespace": 6,
        "srlimit": MAX_VIDEOS,
        "format": "json"
    }

    response = requests.get(
        API, params=params, headers=HEADERS, timeout=60
    )
    response.raise_for_status()

    results = response.json()["query"]["search"]

    videos = []

    valid_licenses = [
        "cc0",
        "cc by 4.0",
        "cc by 3.0",
        "cc by-sa 4.0",
        "cc by-sa 3.0",
        "public domain"
    ]

    for result in results:

        title = result["title"]

        params = {
            "action": "query",
            "titles": title,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "format": "json"
        }

        data = requests.get(
            API, params=params, headers=HEADERS, timeout=60
        )
        data.raise_for_status()

        pages = data.json()["query"]["pages"]

        for page in pages.values():

            info = page.get("imageinfo", [{}])[0]
            metadata = info.get("extmetadata", {})

            license_name = metadata.get(
                "LicenseShortName", {}
            ).get("value", "")

            print("Checking licence:", title, license_name)

            license_clean = license_name.strip().lower()

            if license_clean not in valid_licenses:
                continue

            url = info.get("url", "")

            extension = Path(
                urlparse(url).path
            ).suffix.lower()

            if extension not in (
                ".mp4", ".webm", ".ogv", ".mov"
            ):
                continue

            videos.append({
                "title": title,
                "url": url,
                "license": license_name,
                "artist": metadata.get(
                    "Artist", {}
                ).get("value", "Unknown"),
                "credit": metadata.get(
                    "Credit", {}
                ).get("value", "")
            })

    return videos


def download_video(video, number):

    filename = DOWNLOADS / f"source_{number}.mp4"

    response = requests.get(
        video["url"], timeout=300
    )
    response.raise_for_status()

    with open(filename, "wb") as file:
        file.write(response.content)

    return filename


def get_duration(video_file):

    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video_file)
        ],
        capture_output=True,
        text=True,
        check=True
    )

    return float(result.stdout.strip())


def format_srt_time(seconds):

    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    seconds = seconds % 60

    return f"{hours:02}:{minutes:02}:{seconds:06.3f}".replace(".", ",")


def create_clips(video_file, number):

    print("Transcribing video...")

    result = model.transcribe(str(video_file))
    segments = result["segments"]

    duration = get_duration(video_file)

    clips = []

    clip_length = min(60, duration / CLIPS_PER_VIDEO)

    for i in range(CLIPS_PER_VIDEO):

        start = i * clip_length
        end = min(start + clip_length, duration)

        if end - start < 15:
            continue

        output = DOWNLOADS / f"clip_{number}_{i+1}.mp4"
        subtitle_file = DOWNLOADS / f"clip_{number}_{i+1}.srt"

        subtitles = []

        for segment in segments:

            if segment["end"] <= start or segment["start"] >= end:
                continue

            subtitle_start = max(0, segment["start"] - start)
            subtitle_end = min(
                end - start,
                segment["end"] - start
            )

            subtitles.append(
                f"{len(subtitles)+1}\n"
                f"{format_srt_time(subtitle_start)} --> "
                f"{format_srt_time(subtitle_end)}\n"
                f"{segment['text'].strip()}\n"
            )

        with open(subtitle_file, "w", encoding="utf-8") as file:
            file.write("\n".join(subtitles))

        command = [
            "ffmpeg", "-y",
            "-ss", str(start),
            "-i", str(video_file),
            "-t", str(end - start),
            "-vf",
            f"scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,subtitles={subtitle_file}",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-c:a", "aac",
            str(output)
        ]

        subprocess.run(command, check=True)

        clips.append(output)

        print("Created:", output)

    return clips


def upload_private(filename, video):

    description = (
        f"Source: {video['title']}\n"
        f"Creator: {video['artist']}\n"
        f"Licence: {video['license']}\n"
        f"Credit: {video['credit']}\n"
        f"Source URL: {video['url']}\n"
    )

    body = {
        "snippet": {
            "title": filename.stem[:100],
            "description": description[:5000],
            "categoryId": "22"
        },
        "status": {
            "privacyStatus": "private"
        }
    }

    media = MediaFileUpload(
        str(filename),
        mimetype="video/mp4",
        resumable=True
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media
    )

    result = request.execute()

    print("Uploaded privately:", result["id"])


def main():

    videos = search_videos()

    if not videos:
        print("No eligible videos found.")
        return

    for number, video in enumerate(videos, 1):

        print("Processing:", video["title"])

        source = download_video(video, number)

        clips = create_clips(source, number)

        for clip in clips:
            upload_private(clip, video)

    print("ALL DONE!")


if __name__ == "__main__":
    main()
