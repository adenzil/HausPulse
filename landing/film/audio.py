"""Align the Descript narration export and its transcript to the picture edit."""

import argparse
import subprocess
from itertools import pairwise
from pathlib import Path

FILM = Path(__file__).resolve().parent
WORK = FILM.parents[1] / ".local/film"
PUBLIC = FILM.parent / "public"
DURATION = 74
RATE = 48000
FRAME_SIZE = 4
# Source clip boundaries in the Descript composition, then starts in the picture.
SOURCE = [0, 2.48, 7.28, 11.60, 16.40, 19.28, 23.76, 27.60, 35.04, 42.16,
          46.96, 50.96, 55.20, 58.96, 62]
PICTURE = [0.65, 3.80, 8.35, 14.70, 22.20, 26.60, 33.75, 37.60, 45.45, 52.00,
           56.80, 61.10, 65.50, 70.60, DURATION]
SLOTS = [
    (start, end, frame, max(1, (end - start) / (following - frame - 0.12)))
    for (start, end), (frame, following) in zip(pairwise(SOURCE), pairwise(PICTURE), strict=True)
]


def seconds(timestamp):
    hour, minute, second = timestamp.replace(",", ".").split(":")
    return 3600 * int(hour) + 60 * int(minute) + float(second)


def stamp(value):
    millis = round(value * 1000)
    minutes, millis = divmod(millis, 60000)
    second, millis = divmod(millis, 1000)
    return f"00:{minutes:02}:{second:02}.{millis:03}"


def captions():
    result = ["WEBVTT", ""]
    for cue in (FILM / "narration.srt").read_text(encoding="utf-8").strip().split("\n\n"):
        _, timing, *lines = cue.splitlines()
        first, last = map(seconds, timing.split(" --> "))
        # Descript's subtitle export can round a clip's start down by a millisecond.
        start, end, frame, tempo = next(slot for slot in reversed(SLOTS) if slot[0] <= first + 0.015)
        align_start = frame + (max(first, start) - start) / tempo
        align_end = frame + (min(last, end) - start) / tempo
        result.extend([f"{stamp(align_start)} --> {stamp(align_end)}", *lines, ""])
    (PUBLIC / "hauspulse.en.vtt").write_text("\n".join(result), encoding="utf-8")


def align(voiceover):
    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
        "default=noprint_wrappers=1:nokey=1", str(voiceover),
    ]))
    if abs(duration - SOURCE[-1]) > 0.25:
        raise SystemExit(f"Expected the 62-second Descript master, got {duration:.2f} seconds.")
    assembled = bytearray(DURATION * RATE * FRAME_SIZE)
    for start, end, frame, tempo in SLOTS:
        clip = subprocess.check_output([
            "ffmpeg", "-loglevel", "error", "-ss", str(start), "-t", str(end - start),
            "-i", str(voiceover), "-af", f"atempo={tempo:.8f}",
            "-ac", "2", "-ar", str(RATE), "-f", "s16le", "-",
        ])
        if not clip:
            raise RuntimeError(f"No audio decoded for the Descript cue at {start:.2f} seconds.")
        offset = round(frame * RATE) * FRAME_SIZE
        assembled[offset:offset + len(clip)] = clip
    subprocess.run([
        "ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", "2",
        "-i", "-", "-af", "loudnorm=I=-17:LRA=8:TP=-1.5", "-ar", str(RATE),
        str(WORK / "descript-aligned.wav"),
    ], input=assembled, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voiceover", type=Path, help="Original local Descript audio export.")
    args = parser.parse_args()
    if args.voiceover:
        align(args.voiceover)
    captions()


if __name__ == "__main__":
    main()
