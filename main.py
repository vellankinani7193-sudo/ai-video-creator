
import os
import re
import json
import urllib.request
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from gtts import gTTS

API_KEY = os.environ["GEMINI_API_KEY"]
MODEL = "gemini-3.8-flash"

OUTPUT = Path("output")
OUTPUT.mkdir(exist_ok=True)

def generate_story():
    prompt = """
Create an original children's moral story for a YouTube Short.

Requirements:
- English language
- 6 short scenes
- Around 45 to 55 seconds when narrated
- Interesting beginning and ending
- One clear moral
- Family-friendly language

Return exactly this format:

TITLE: Story title

SCENE 1: narration
SCENE 2: narration
SCENE 3: narration
SCENE 4: narration
SCENE 5: narration
SCENE 6: narration

Do not add anything else.
"""

    url = (
        f"https://generativelanguage.googleapis.com/"
        f"v1beta/models/{MODEL}:generateContent"
    )

    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}]
    }).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": API_KEY
        }
    )

    with urllib.request.urlopen(request, timeout=90) as response:
        result = json.loads(response.read())

    return result["candidates"][0]["content"]["parts"][0]["text"]


def make_scene_card(number, title, narration):
    width, height = 1080, 1920

    img = Image.new("RGB", (width, height))
    pixels = img.load()

    for y in range(height):
        for x in range(width):
            pixels[x, y] = (
                30,
                int(70 + 50 * y / height),
                int(120 + 70 * x / width)
            )

    draw = ImageDraw.Draw(img)

    try:
        title_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            65
        )
        text_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            48
        )
    except OSError:
        title_font = ImageFont.load_default()
        text_font = ImageFont.load_default()

    draw.text(
        (70, 180),
        "A MORAL STORY",
        fill="yellow",
        font=title_font
    )

    draw.text(
        (70, 350),
        title,
        fill="white",
        font=text_font
    )

    lines = textwrap.wrap(narration, width=25)

    y = 800
    for line in lines:
        draw.text(
            (70, y),
            line,
            fill="white",
            font=text_font
        )
        y += 75

    draw.text(
        (70, 1700),
        f"SCENE {number} / 6",
        fill="yellow",
        font=text_font
    )

    img.save(OUTPUT / f"scene{number}.jpg", quality=90)


def create_video(title, scenes):
    narration = " ".join(scenes)

    with open(OUTPUT / "narration.txt", "w", encoding="utf-8") as f:
        f.write(narration)

    gTTS(text=narration, lang="en").save(
        str(OUTPUT / "narration.mp3")
    )

    for index, scene in enumerate(scenes, start=1):
        make_scene_card(index, title, scene)

    concat_file = OUTPUT / "scenes.txt"

    with open(concat_file, "w", encoding="utf-8") as f:
        for index in range(1, 7):
            f.write(f"file 'scene{index}.jpg'\n")
            f.write("duration 8\n")
        f.write("file 'scene6.jpg'\n")

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", "output/scenes.txt",
        "-i", "output/narration.mp3",
        "-vf",
        "scale=1080:1920:force_original_aspect_ratio=decrease,"
        "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
        "-c:v", "libx264",
        "-r", "30",
        "-c:a", "aac",
        "-shortest",
        "output/final_video.mp4"
    ], check=True)

    print("VIDEO CREATED SUCCESSFULLY!")


def main():
    print("Generating your AI story...")

    result = generate_story()

    title_match = re.search(
        r"TITLE:\s*(.+)",
        result
    )

    title = (
        title_match.group(1).strip()
        if title_match else "A Moral Story"
    )

    scenes = re.findall(
        r"SCENE\s+\d+\s*:\s*(.+?)(?=\nSCENE\s+\d+\s*:|\Z)",
        result,
        re.S
    )

    scenes = [s.strip() for s in scenes]

    if len(scenes) != 6:
        raise ValueError(
            f"Expected 6 scenes but received {len(scenes)}"
        )

    create_video(title, scenes)

    print("Finished:", OUTPUT / "final_video.mp4")


if __name__ == "__main__":
    main()
