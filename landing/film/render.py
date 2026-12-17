"""Render locally from landing/ with Chrome and FFmpeg."""
import base64
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", args=["--allow-file-access-from-files"])
    page = browser.new_page()
    page.goto(Path("film/story.html").resolve().as_uri())
    page.evaluate("ready")
    with subprocess.Popen([
        "ffmpeg", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", "24",
        "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19",
        "-movflags", "+faststart", "public/hauspulse.mp4",
    ], stdin=subprocess.PIPE) as encoder:
        for frame in range(30 * 24):
            data = page.evaluate("time => draw(time)", frame / 24)
            encoder.stdin.write(base64.b64decode(data.split(",")[1]))
    if encoder.returncode:
        raise SystemExit(encoder.returncode)
