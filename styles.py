import subprocess

STYLES = {
    "mrbeast": (
        "FontName=DejaVu Sans,"
        "FontSize=20,"
        "Bold=1,"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H000000FF,"
        "Outline=3,"
        "Alignment=2"
    ),

    "hormozi": (
        "FontName=DejaVu Sans,"
        "FontSize=22,"
        "Bold=1,"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,"
        "Outline=3,"
        "Alignment=2"
    ),

    "simple": (
        "FontName=DejaVu Sans,"
        "FontSize=18,"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,"
        "Outline=2,"
        "Alignment=2"
    )
}

def add_subtitles(video, subtitle, style, output):
    style_settings = STYLES.get(style, STYLES["simple"])

    command = [
        "ffmpeg", "-y",
        "-i", video,
        "-vf", f"subtitles={subtitle}:force_style='{style_settings}'",
        "-c:a", "copy",
        output
    ]

    subprocess.run(command, check=True)

print("Three subtitle styles are ready!")
