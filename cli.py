"""Step 1: try extraction without Telegram.

    python cli.py "রিনা মণ্ডল, সাত মাসের পোয়াতি, প্রেসার মাপলাম"
    python cli.py --audio tests/samples/audio/rina.ogg
    python cli.py            # interactive: type lines, Ctrl-D to quit
"""
from __future__ import annotations

import argparse
import mimetypes
import sys

from asha_sathi import asr, formatting
from asha_sathi.extract import extract


def run(text: str) -> None:
    e = extract(text)
    print(e.model_dump_json(indent=2))
    print("\n--- Telegram reply preview ---\n" + formatting.entry_summary(e) + "\n")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("text", nargs="?")
    p.add_argument("--audio", help="path to an audio file (ogg/mp3/wav/m4a)")
    a = p.parse_args()

    if a.audio:
        mime = mimetypes.guess_type(a.audio)[0] or "audio/ogg"
        with open(a.audio, "rb") as f:
            text = asr.transcribe(f.read(), mime)
        print(f"[transcript] {text}\n")
        return run(text)
    if a.text:
        return run(a.text)
    print("বাংলায় লিখুন (Ctrl-D to quit):")
    for line in sys.stdin:
        if line.strip():
            run(line)


if __name__ == "__main__":
    main()
