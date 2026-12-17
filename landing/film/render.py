"""Edit and render the HausPulse film with Chrome and FFmpeg."""

import argparse
import base64
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

FILM = Path(__file__).resolve().parent
ROOT = FILM.parents[1]
WORK = ROOT / ".local/film"
PUBLIC = ROOT / "landing/public"
FPS = 24
SECONDS = 74
PICTURE = WORK / "picture.mp4"
CUTS = {
    "building": (1.0, 3.5),
    "shower": (0.25, 4.1),
    "woman3": (0.5, 3.7),
    "man": (1.1, 3.7),
    "woman": (0.5, 3.7),
    "man2": (1.8, 3.7),
    "lift": (0.9, 0.9),
    "woman2": (0.3, 3.7),
}


def frames_for(name):
    start, length = CUTS[name]
    output = WORK / "frames" / name
    output.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-ss", str(start),
         "-i", str(WORK / "clips" / f"{name}.mp4"), "-t", str(length),
         "-vf", f"fps={FPS},scale=1600:-2", "-an", "-q:v", "3",
         "-threads", "2", "-start_number", "0", str(output / "%04d.jpg")],
        check=True,
    )


def still(page, time):
    data = page.evaluate("time => draw(time)", time)
    return base64.b64decode(data.split(",", 1)[1])


def encode(page):
    command = [
        "ffmpeg", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS),
        "-i", "-", "-an", "-c:v", "libx264", "-preset", "fast",
        "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(PICTURE),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for frame in range(SECONDS * FPS):
            encoder.stdin.write(still(page, frame / FPS))
            if frame % (8 * FPS) == 0:
                print(f"Rendered {frame // FPS}/{SECONDS} seconds", flush=True)
    if encoder.returncode:
        raise SystemExit(encoder.returncode)


def package(audio):
    result = WORK / "hauspulse.mp4"
    command = [
        "ffmpeg", "-loglevel", "error", "-y", "-i", str(PICTURE), "-i", str(audio),
        "-i", str(PUBLIC / "hauspulse.en.vtt"), "-map", "0:v", "-map", "1:a", "-map", "2:s",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-c:s", "mov_text",
        "-metadata:s:s:0", "language=eng", "-t", str(SECONDS), "-movflags", "+faststart",
        str(result),
    ]
    subprocess.run(command, check=True)
    result.replace(PUBLIC / "hauspulse.mp4")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--stills", type=float, nargs="+", help="Render preview frames only.")
    mode.add_argument("--audio", type=Path, help="Package the rendered picture with Descript audio.")
    args = parser.parse_args()
    if args.audio:
        package(args.audio)
        return
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(frames_for, CUTS))
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", args=["--allow-file-access-from-files"])
        page = browser.new_page()
        page.goto((FILM / "story.html").as_uri())
        page.evaluate("ready")
        if args.stills:
            for time in args.stills:
                (WORK / f"film-{time:.2f}.jpg").write_bytes(still(page, time))
        else:
            encode(page)


if __name__ == "__main__":
    main()
