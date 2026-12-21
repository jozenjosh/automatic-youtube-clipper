import os
import re
import time
import requests
import subprocess
from pathlib import Path
from urllib.parse import quote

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

ARCHIVE_API = "https://archive.org/advancedsearch.php"

HEADERS = {
    "User-Agent": "AutomaticYouTubeClipper/1.0"
}

VALID_LICENSES = [
    "creativecommons.org/publicdomain/zero/1.0",
    "creativecommons.org/licenses/by/4.0",
    "creativecommons.org/licenses/by/3.0",
    "creativecommons.org/licenses/by-sa/4.0",
    "creativecommons.org/licenses/by-sa/3.0",
    "creativecommons.org/publicdomain/mark/1.0"
]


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


def search_videos():

    print("Searching Internet Archive...")

    params = {
        "q": f"mediatype:movies AND title:({SEARCH_TERM})",
        "fl[]": ["identifier", "title"],
        "rows": 50,
        "page": 1,
        "output": "json",
        "sort[]": "downloads desc"
    }

    response = requests.get(
        ARCHIVE_API,
        params=params,
        headers=HEADERS,
        timeout=90
    )

    response.raise_for_status()

    results = response.json().get(
        "response", {}
    ).get("docs", [])

    videos = []

    for item in results:

        identifier = item.get("identifier")

        if not identifier:
            continue

        print("Checking:", item.get("title", identifier))

        metadata_url = (
            f"https://archive.org/metadata/{quote(identifier)}"
        )

        response = requests.get(
            metadata_url,
            headers=HEADERS,
            timeout=90
        )

        response.raise_for_status()

        metadata = response.json()
        details = metadata.get("metadata", {})

        license_url = str(
            details.get("licenseurl", "")
        ).lower()

        if not any(
            license in license_url
            for license in VALID_LICENSES
        ):
            print("Skipped: licence not approved.")
            continue

        files = metadata.get("files", [])

        video_file = None

        for file in files:

            name = file.get("name", "")
            extension = Path(name).suffix.lower()

            if extension not in (".mp4", ".webm", ".mov"):
                continue

            if file.get("private") == "true":
                continue

            try:
                size = int(file.get("size", 0))
            except (TypeError, ValueError):
                continue

            if size <= 0 or size > 500_000_000:
                continue

            if extension == ".mp4":
                video_file = file
                break

            if video_file is None:
                video_file = file

        if not video_file:
            print("Skipped: no suitable video file.")
            continue

        videos.append({
            "title": details.get(
                "title", item.get("title", identifier)
            ),
            "identifier": identifier,
            "filename": video_file["name"],
            "license": license_url,
            "artist": details.get(
                "creator", "Unknown"
            )
        })

        if len(videos) >= MAX_VIDEOS:
            break

    return videos


def download_video(video, number):

    filename = DOWNLOADS / (
        f"source_{number}"
        f"{Path(video['filename']).suffix.lower()}"
    )

    url = (
        f"https://archive.org/download/"
        f"{quote(video['identifier'], safe='')}/"
        f"{quote(video['filename'], safe='/')}"
    )

    print("Downloading:", video["title"])

    for attempt in range(5):

        try:
            with requests.get(
                url,
                headers=HEADERS,
                timeout=300,
                stream=True
            ) as response:

                response.raise_for_status()

                with open(filename, "wb") as file:
                    for chunk in response.iter_content(
                        chunk_size=1024 * 1024
                    ):
                        if chunk:
                            file.write(chunk)

            if filename.exists() and filename.stat().st_size > 0:
                return filename

        except requests.RequestException as error:

            print("Download error:", error)

            if filename.exists():
                filename.unlink()

            time.sleep(20 * (attempt + 1))

    raise RuntimeError("Video download failed after 5 attempts.")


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

    return (
        f"{hours:02}:{minutes:02}:{seconds:06.3f}"
        .replace(".", ",")
    )


def score_moment(text, duration):
    words = re.findall(r"\b\w+\b", text.lower())

    if not words:
        return 0

    keywords = [
        "wow", "amazing", "crazy", "unbelievable",
        "incredible", "secret", "mistake", "never",
        "best", "worst", "surprise", "danger",
        "problem", "finally", "discover", "found",
        "win", "won", "lose", "lost", "shocking",
        "important", " unbelievable"
    ]

    keyword_score = sum(
        1 for word in keywords
        if word.strip() in words
    )

    speech_rate = len(words) / max(duration, 1)

    unique_ratio = len(set(words)) / max(len(words), 1)

    excitement = text.count("!") + text.count("?")

    return (
        speech_rate * 3
        + keyword_score * 2
        + excitement
        + unique_ratio
    )


def create_clips(video_file, number):

    print("Transcribing video...")

    result = model.transcribe(str(video_file))
    segments = result["segments"]

    duration = get_duration(video_file)

    if duration < 15:
        print("Video is too short.")
        return []

    clip_length = min(
        60,
        max(15, duration / CLIPS_PER_VIDEO)
    )

    candidates = []
    step = max(5, clip_length / 4)

    start = 0

    while start + clip_length <= duration:

        end = start + clip_length

        text = " ".join(
            segment["text"].strip()
            for segment in segments
            if segment["end"] > start
            and segment["start"] < end
        )

        score = score_moment(text, clip_length)

        candidates.append((score, start, end))

        start += step

    if not candidates:
        candidates.append((0, 0, duration))

    candidates.sort(reverse=True)

    selected = []

    for score, start, end in candidates:

        overlaps = any(
            start < old_end and end > old_start
            for old_start, old_end in selected
        )

        if not overlaps:
            selected.append((start, end))

        if len(selected) >= CLIPS_PER_VIDEO:
            break

    selected.sort()

    clips = []

    for i, (start, end) in enumerate(selected):

        output = DOWNLOADS / f"clip_{number}_{i+1}.mp4"

        subtitle_file = DOWNLOADS / (
            f"clip_{number}_{i+1}.srt"
        )

        subtitles = []

        for segment in segments:

            if (
                segment["end"] <= start
                or segment["start"] >= end
            ):
                continue

            subtitle_start = max(
                0, segment["start"] - start
            )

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

        with open(
            subtitle_file,
            "w",
            encoding="utf-8"
        ) as file:

            file.write("\n".join(subtitles))

        subtitle_path = str(
            subtitle_file.resolve()
        ).replace("\\", "/").replace(":", "\\:")

        command = [
            "ffmpeg",
            "-y",
            "-ss", str(start),
            "-i", str(video_file),
            "-t", str(end - start),
            "-vf",
            (
                "scale=1080:1920:"
                "force_original_aspect_ratio=increase,"
                "crop=1080:1920,"
                f"subtitles='{subtitle_path}'"
            ),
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
def upload_private(filename, video):

    print("Preparing video:", filename)

    # Read subtitles
    subtitle_file = filename.with_suffix(".srt")
    spoken_text = ""

    if subtitle_file.exists():
        with open(subtitle_file, "r", encoding="utf-8") as file:
            spoken_text = file.read()

    spoken_text = re.sub(
        r"\d+\s+\d{2}:\d{2}:\d{2},\d{3} --> \d{2}:\d{2}:\d{2},\d{3}",
        "",
        spoken_text
    )

    spoken_text = re.sub(r"\s+", " ", spoken_text).strip()

    # Generate title
    words = spoken_text.split()

    if words:
        title = " ".join(words[:10]).strip(".,!?")
        title = title.capitalize()
    else:
        title = "Interesting Moment"

    title = title[:90]

    # Generate description
    description = (
        f"{title}\n\n"
        "Watch this interesting moment!\n\n"
        f"Source: {video['title']}\n"
        f"Creator: {video['artist']}\n"
        f"Licence: {video['license']}\n"
        f"Original video: https://archive.org/details/"
        f"{video['identifier']}\n\n"
        "#Shorts #Interesting #Videos"
    )

    # Create thumbnail from video
    thumbnail = filename.with_suffix(".jpg")

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-ss", "2",
            "-i", str(filename),
            "-frames:v", "1",
            "-vf", "scale=1280:720",
            "-q:v", "2",
            str(thumbnail)
        ],
        check=True
    )

    print("Thumbnail created:", thumbnail)

    # Prepare YouTube upload
    body = {
        "snippet": {
            "title": title,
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

    video_id = result["id"]

    print("Video uploaded privately:", video_id)

    # Upload custom thumbnail
    thumbnail_media = MediaFileUpload(
        str(thumbnail),
        mimetype="image/jpeg"
    )

    youtube.thumbnails().set(
        videoId=video_id,
        media_body=thumbnail_media
    ).execute()

    print("Thumbnail uploaded successfully!")


def main():

    videos = search_videos()

    if not videos:
        print("No eligible licensed videos found.")
        return

    print("Loading Whisper...")
    global model
    model = whisper.load_model("base")

    for number, video in enumerate(videos, 1):

        print("Processing:", video["title"])

        source = download_video(video, number)

        clips = create_clips(source, number)

        for clip in clips:
            upload_private(clip, video)

    print("ALL DONE!")


if __name__ == "__main__":
    main()
