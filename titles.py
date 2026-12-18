import re

def generate_title(transcript):
    text = transcript.strip()

    if not text:
        return "WATCH THIS!"

    words = re.findall(r"\b[A-Za-z0-9']+\b", text)

    title = " ".join(words[:8])

    return title.upper() + "!"

def save_title(title, filename="title.txt"):
    with open(filename, "w", encoding="utf-8") as file:
        file.write(title)

print("Automatic title generator ready!")
