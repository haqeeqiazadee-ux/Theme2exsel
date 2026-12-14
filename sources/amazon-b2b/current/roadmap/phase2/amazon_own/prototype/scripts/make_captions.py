"""Transcribe the manufacturer video locally and write a WebVTT caption file.

Runs faster-whisper on this machine: nothing is uploaded, nothing is bought, and the
manufacturer's file is not sent to a third party. The output is a DRAFT - machine
transcription of a marketing voice-over is usually very good but not automatically
conforming, so the text is printed for a human to read against the product facts before it
goes near the page.

Cue shaping follows the usual broadcast conventions: at most two lines, about 42
characters a line, roughly 1-7 seconds a cue.
"""
import argparse
import json
import pathlib
import sys
import textwrap
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
URL = "https://objects.icecat.biz/objects/110258742_66739808.mp4"
HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128 Safari/537.36",
        "Referer": "https://www.icecat.biz/"}
MAX_CHARS = 42
MAX_LINES = 2


def ts(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--model", default="medium.en", help="small.en is faster; medium.en reads better")
    ap.add_argument("--out", default=str(HERE / "captions_draft.vtt"))
    a = ap.parse_args()

    mp4 = HERE / "video_source.mp4"
    if not mp4.exists():
        req = urllib.request.Request(a.url, headers=HDRS)
        with urllib.request.urlopen(req, timeout=180) as r, mp4.open("wb") as fh:
            fh.write(r.read())
    print(f"source {mp4.name}: {mp4.stat().st_size / 1e6:.1f} MB")

    from faster_whisper import WhisperModel                                     # noqa: PLC0415
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(mp4), language="en", vad_filter=True,
                                      beam_size=5, word_timestamps=False)
    segs = [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments if s.text.strip()]

    lines = ["WEBVTT", "",
             "NOTE", f"Draft transcription of the manufacturer's product video, produced locally with",
             f"faster-whisper {a.model}. Reviewed against the product data before publication.", ""]
    for i, s in enumerate(segs, 1):
        wrapped = textwrap.wrap(s["text"], width=MAX_CHARS)[:MAX_LINES]
        lines += [str(i), f"{ts(s['start'])} --> {ts(s['end'])}", *wrapped, ""]
    pathlib.Path(a.out).write_text("\n".join(lines), encoding="utf-8")

    (HERE / "captions_draft.json").write_text(json.dumps(
        {"model": a.model, "language": info.language, "language_probability": round(info.language_probability, 3),
         "duration_s": round(info.duration, 2), "segments": segs}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"language {info.language} ({info.language_probability:.0%}) | {len(segs)} cues | {a.out}\n")
    for s in segs:
        print(f"  [{ts(s['start'])}] {s['text']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
