import os
import re
import json
import time
import requests

API_KEY = os.getenv("CLIPSDK_API_KEY")
VIDEO_URL = os.getenv("VIDEO_URL")

if not API_KEY:
    raise ValueError("Missing CLIPSDK_API_KEY secret")

if not VIDEO_URL:
    raise ValueError("Please provide a YouTube video URL")

os.makedirs("downloads", exist_ok=True)

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

payload = {
    "video_url": VIDEO_URL,
    "clips": 5,
    "min_seconds": 20,
    "max_seconds": 60,
    "aspect": "9:16",
    "reframe": "auto",
    "captions": "bold",
    "hook": True
}

print("Starting automatic clipping...")

response = requests.post(
    "https://api.clipsdk.com/v1/clips?wait=300",
    headers=headers,
    json=payload,
    timeout=360
)

response.raise_for_status()

data = response.json()
job = data.get("job", data)

while job.get("status") in ["queued", "running"]:
    print("Clipping in progress...")
    time.sleep(10)

    job_id = job.get("id")

    if not job_id:
        raise RuntimeError("Missing job ID")

    result = requests.get(
        f"https://api.clipsdk.com/v1/jobs/{job_id}?wait=60",
        headers=headers,
        timeout=90
    )

    result.raise_for_status()
    job = result.json().get("job", result.json())

if job.get("status") != "succeeded":
    raise RuntimeError(
        f"Clipping failed: {json.dumps(job.get('error'))}"
    )

clips = job.get("result", {}).get("clips", [])

if not clips:
    raise RuntimeError("No clips were returned")

metadata = []

for clip in clips:
    rank = clip.get("rank", 0)
    title = clip.get("title", f"clip_{rank}")

    safe_title = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        title
    )[:60]

    filename = f"downloads/clip_{rank}_{safe_title}.mp4"

    print(f"Downloading clip {rank}: {title}")

    video = requests.get(
        clip["video"],
        timeout=180
    )

    video.raise_for_status()

    with open(filename, "wb") as file:
        file.write(video.content)

    metadata.append({
        "rank": rank,
        "title": title,
        "score": clip.get("score"),
        "caption": clip.get("post_caption"),
        "video_file": filename
    })

with open("downloads/clip_details.json", "w") as file:
    json.dump(metadata, file, indent=4)

print(f"SUCCESS! Downloaded {len(clips)} clips.")
