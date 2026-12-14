"""Read the real pixel dimensions out of the MP4 so the player can be given the exact
aspect ratio. Black bars appear when the element's ratio does not match the file's; the
founder asked for no frame borders, so guessing 16:9 is not good enough.

Parses the ISO-BMFF box tree for the video track's tkhd (width/height are 16.16 fixed
point at the end of the box) - no ffprobe on this machine."""
import json, pathlib, re, struct, urllib.request

URL = "https://objects.icecat.biz/objects/110258742_66739808.mp4"
HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128 Safari/537.36",
        "Referer": "https://www.icecat.biz/", "Range": "bytes=0-524287"}


def boxes(buf: bytes, start: int = 0, end: int | None = None):
    end = len(buf) if end is None else end
    i = start
    while i + 8 <= end:
        size = struct.unpack(">I", buf[i:i + 4])[0]
        typ = buf[i + 4:i + 8].decode("latin-1")
        if size == 0:
            size = end - i
        if size < 8:
            break
        yield typ, i + 8, i + size
        i += size


req = urllib.request.Request(URL, headers=HDRS)
with urllib.request.urlopen(req, timeout=60) as r:
    buf = r.read()
    status = r.status
out = {"url": URL, "http": status, "bytes_probed": len(buf)}

tracks = []
for typ, s, e in boxes(buf):
    if typ != "moov":
        continue
    for t2, s2, e2 in boxes(buf, s, e):
        if t2 != "trak":
            continue
        info = {}
        for t3, s3, e3 in boxes(buf, s2, e2):
            if t3 == "tkhd":
                ver = buf[s3]
                off = s3 + (32 if ver == 1 else 20) + 60          # after version/flags/times/reserved/matrix
                w, h = struct.unpack(">II", buf[off:off + 8])
                info["width"] = w / 65536.0
                info["height"] = h / 65536.0
            if t3 == "mdia":
                for t4, s4, e4 in boxes(buf, s3, e3):
                    if t4 == "hdlr":
                        info["handler"] = buf[s4 + 8:s4 + 12].decode("latin-1")
        tracks.append(info)
out["tracks"] = tracks
vid = next((t for t in tracks if t.get("handler") == "vide" and t.get("width")), None)
if vid:
    w, h = int(round(vid["width"])), int(round(vid["height"]))
    from math import gcd
    g = gcd(w, h) or 1
    out["video_px"] = {"w": w, "h": h, "ratio": f"{w // g}/{h // g}", "decimal": round(w / h, 4)}
out["has_audio"] = any(t.get("handler") == "soun" for t in tracks)
pathlib.Path(__file__).with_name("mp4_probe.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k != "tracks"}, indent=1))
