"""Synthesize a licensed local Hindi voice and time each caption from its audio."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")
import numpy as np
import soundfile as sf
import torch
from kokoro import KPipeline

from editorial import PACING, PRONUNCIATION, speech_parts, validate_brief

ROOT = Path(__file__).resolve().parent
FPS = 30
RATE = 24000
VOICE = "hm_psi"
TERMS = re.compile(r"(?<![A-Za-z])(" + "|".join(map(re.escape, PRONUNCIATION)) + r")(?![A-Za-z])")


def spoken_text(text: str) -> str:
    return TERMS.sub(lambda match: PRONUNCIATION[match.group()], " ".join(text.split()))


def trim_edges(audio: np.ndarray) -> np.ndarray:
    # Limit trimming to the edges and keep a small buffer around quiet consonants.
    window = RATE // 100
    count = len(audio) // window
    if count == 0:
        return audio
    rms = np.sqrt(np.mean(audio[:count * window].reshape(-1, window) ** 2, axis=1))
    active = np.flatnonzero(rms > max(0.0015, float(rms.max()) * 0.02))
    if not active.size:
        raise ValueError("Synthesized phrase contains no speech.")
    start = max(0, int(active[0]) * window - 4 * window)
    end = min(len(audio), (int(active[-1]) + 1) * window + 6 * window)
    return audio[start:end]



def prepare(script_path: Path) -> None:
    torch.set_num_threads(2)
    data = json.loads(script_path.read_text())
    validate_brief(data)
    voice = KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M", device="cpu")
    samples = []
    cursor = 0
    with tempfile.TemporaryDirectory() as scratch:
        for scene in data["scenes"]:
            scene["start"] = cursor // (RATE // FPS)
            scene["captions"] = []
            speed, pause_ms = PACING.get(scene.get("beat", scene["kind"]), (1.09, 100))
            for phrase in scene.pop("speech"):
                text, caption = speech_parts(phrase)
                spoken = [
                    audio.detach().cpu().numpy()
                    for _, _, audio in voice(spoken_text(text), voice=VOICE, speed=speed)
                ]
                if not spoken:
                    raise RuntimeError(f"No audio for {caption}")
                audio = trim_edges(np.concatenate(spoken))
                packet = RATE // FPS
                length = ((len(audio) + RATE * pause_ms // 1000 + packet - 1) // packet) * packet
                scene["captions"].append({
                    "text": caption, "start": cursor // packet,
                    "end": (cursor + length) // packet,
                })
                samples.append(np.pad(audio, (0, length - len(audio))))
                cursor += length
            scene["end"] = cursor // (RATE // FPS)
        duration = cursor / RATE
        if not 30 <= duration <= 60:
            raise ValueError(f"Expected 30–60 seconds, got {duration:.2f}")
        audio_file = Path(scratch) / "raw.wav"
        sf.write(audio_file, np.concatenate(samples), RATE)
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(audio_file),
            "-af", "highpass=f=75,loudnorm=I=-16:TP=-1.5:LRA=7",
            "-ar", "48000", str(ROOT / "public/voice.wav")
        ], check=True)
    (ROOT / "src/timeline.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"Prepared {duration:.2f} seconds of narration.")


if __name__ == "__main__":
    import sys
    prepare(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "script.json")
