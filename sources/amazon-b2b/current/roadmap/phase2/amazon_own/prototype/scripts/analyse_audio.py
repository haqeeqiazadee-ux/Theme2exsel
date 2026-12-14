"""Is there anything to caption?

Whisper returned a single "You" - its usual hallucination on audio with no speech. Before
anyone buys a transcription of a 73-second file, establish what the audio actually
contains: decode the track, measure level over time, and re-run recognition with the voice
filter OFF so nothing is silently discarded. Music with no narration is a different
compliance question from a voice-over.

    python -X utf8 scripts/analyse_audio.py path/to/video.mp4

Writes audio_analysis.json beside the video. Run this BEFORE paying anyone to caption a
manufacturer clip: most of them are music beds, and there is nothing to transcribe.
"""
import json, math, pathlib, statistics, sys

import av
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
MP4 = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "video_source.mp4"
if not MP4.exists():
    sys.exit(f"no such file: {MP4}\nusage: analyse_audio.py <video.mp4>")

container = av.open(str(MP4))
stream = next((s for s in container.streams if s.type == "audio"), None)
if stream is None:
    sys.exit("no audio stream at all")
print(f"audio: codec={stream.codec_context.name} rate={stream.codec_context.sample_rate} "
      f"channels={stream.codec_context.channels}")

resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
chunks = []
for frame in container.decode(stream):
    for out in resampler.resample(frame):
        chunks.append(out.to_ndarray().reshape(-1))
container.close()
pcm = np.concatenate(chunks).astype(np.float32) / 32768.0
dur = len(pcm) / 16000
print(f"decoded {dur:.1f}s of mono 16k")

# level per second, and how much of the file is meaningfully above the noise floor
win = 16000
levels = []
for i in range(0, len(pcm) - win + 1, win):
    seg = pcm[i:i + win]
    rms = float(np.sqrt(np.mean(seg ** 2)))
    levels.append(20 * math.log10(rms) if rms > 1e-9 else -120.0)
peak_db = 20 * math.log10(float(np.max(np.abs(pcm))) or 1e-9)
print(f"peak {peak_db:.1f} dBFS | median second {statistics.median(levels):.1f} dBFS | "
      f"quietest {min(levels):.1f} | loudest {max(levels):.1f}")
print("per-second dBFS:", " ".join(f"{x:.0f}" for x in levels))

# spectral flatness: tonal/musical content is far from flat; speech sits in between; a
# near-flat, unchanging spectrum with steady level is usually a music bed or room tone.
spec = np.abs(np.fft.rfft(pcm[:16000 * 8] * np.hanning(min(len(pcm), 16000 * 8)))) + 1e-12
flatness = float(np.exp(np.mean(np.log(spec))) / np.mean(spec))
print(f"spectral flatness (first 8s): {flatness:.4f}")

from faster_whisper import WhisperModel                                          # noqa: E402
model = WhisperModel("medium.en", device="cpu", compute_type="int8")
segments, info = model.transcribe(str(MP4), language="en", vad_filter=False, beam_size=5,
                                  condition_on_previous_text=False, temperature=0.0,
                                  no_speech_threshold=0.45)
segs = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip(),
         "no_speech_prob": round(s.no_speech_prob, 3), "avg_logprob": round(s.avg_logprob, 3)}
        for s in segments]
print(f"\nVAD OFF: {len(segs)} segments")
for s in segs:
    print(f"  [{s['start']:6.2f}-{s['end']:6.2f}] no_speech={s['no_speech_prob']:.2f} "
          f"logprob={s['avg_logprob']:.2f}  {s['text'][:90]}")

(MP4.parent / "audio_analysis.json").write_text(json.dumps(
    {"duration_s": round(dur, 2), "peak_dbfs": round(peak_db, 1),
     "median_second_dbfs": round(statistics.median(levels), 1),
     "per_second_dbfs": [round(x, 1) for x in levels],
     "spectral_flatness_8s": round(flatness, 4), "segments_vad_off": segs}, indent=1), encoding="utf-8")
print(f"\n-> {MP4.parent / 'audio_analysis.json'}")
