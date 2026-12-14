"""Pull evenly spaced frames out of the product video.

There is no narration to transcribe, so the accessibility gap is not captions-for-speech:
it is that everything the video communicates, it communicates VISUALLY. A deaf user misses
nothing; a blind user misses all of it. So the artefact worth producing is a descriptive
transcript, and to write one honestly you have to look at the frames."""
import pathlib

import av

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "frames"
OUT.mkdir(exist_ok=True)
MP4 = HERE / "video_source.mp4"
N = 12

container = av.open(str(MP4))
stream = next(s for s in container.streams if s.type == "video")
duration = float(stream.duration * stream.time_base) if stream.duration else 73.5
targets = [duration * i / (N + 1) for i in range(1, N + 1)]
made = []
for t in targets:
    container.seek(int(t / stream.time_base), stream=stream)
    for frame in container.decode(stream):
        img = frame.to_image()
        img.thumbnail((720, 720))
        p = OUT / f"frame-{t:05.1f}s.jpg"
        img.save(p, "JPEG", quality=72)
        made.append((round(t, 1), p.name, p.stat().st_size // 1024))
        break
container.close()
for t, n, kb in made:
    print(f"  {t:5.1f}s  {n}  {kb} KB")
print(f"{len(made)} frames -> {OUT}")
