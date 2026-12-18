import whisper
import subprocess
import os

def generate_captions(video):
    model = whisper.load_model("base")

    result = model.transcribe(video, word_timestamps=True)

    os.makedirs("subtitles", exist_ok=True)

    subtitle_file = "subtitles/captions.srt"

    with open(subtitle_file, "w", encoding="utf-8") as f:
        for i, segment in enumerate(result["segments"], 1):
            start = segment["start"]
            end = segment["end"]
            text = segment["text"].strip()

            def timestamp(seconds):
                hours = int(seconds // 3600)
                minutes = int((seconds % 3600) // 60)
                secs = int(seconds % 60)
                millis = int((seconds - int(seconds)) * 1000)

                return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"

            f.write(f"{i}\n")
            f.write(f"{timestamp(start)} --> {timestamp(end)}\n")
            f.write(f"{text}\n\n")

    return subtitle_file

print("Automatic subtitle generator ready!")
