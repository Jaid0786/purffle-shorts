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

from editorial import PACING, PRONUNCIATION, display_caption, speech_parts, validate_brief

ROOT = Path(__file__).resolve().parent
FPS = 30
RATE = 24000
VOICE = "hm_omega"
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



def brighten_delivery(audio: np.ndarray) -> np.ndarray:
    """Raise the voice register slightly while retaining its speaking pace."""
    rendered = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error",
        "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "pipe:0",
        "-af", "rubberband=pitch=1.04:formant=preserved:phase=laminar",
        "-f", "f32le", "pipe:1",
    ], input=audio.astype("<f4", copy=False).tobytes(), capture_output=True, check=True)
    return np.frombuffer(rendered.stdout, dtype="<f4")


def verify_master(path: Path, expected_seconds: float) -> None:
    audio, rate = sf.read(path, dtype="float32")
    if (rate != 48_000 or not audio.size or not np.isfinite(audio).all()
            or abs(audio.shape[0] / rate - expected_seconds) > 1 / FPS):
        raise ValueError("Mastered narration does not match the expected audio timeline.")
    peak = float(np.abs(audio).max())
    if not 0.05 <= peak < 0.98:
        raise ValueError(f"Mastered narration is too quiet or risks clipping (peak {peak:.3f}).")


def prepare(script_path: Path) -> None:
    torch.set_num_threads(2)
    data = json.loads(script_path.read_text())
    validate_brief(data)
    voice = KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M", device="cpu")
    samples = []
    cursor = 0
    output = ROOT / "public/voice.wav"
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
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
                audio = trim_edges(brighten_delivery(np.concatenate(spoken)))
                packet = RATE // FPS
                length = ((len(audio) + RATE * pause_ms // 1000 + packet - 1) // packet) * packet
                scene["captions"].append({
                    "text": display_caption(text, caption), "start": cursor // packet,
                    "end": (cursor + len(audio) + packet - 1) // packet,
                })
                samples.append(np.pad(audio, (0, length - len(audio))))
                cursor += length
            scene["end"] = cursor // (RATE // FPS)
        duration = cursor / RATE
        if not 30 <= duration <= 60:
            raise ValueError(f"Expected 30–60 seconds, got {duration:.2f}")
        audio_file = Path(scratch) / "raw.wav"
        sf.write(audio_file, np.concatenate(samples), RATE)
        mastered = Path(scratch) / "mastered.wav"
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(audio_file),
            "-af", "highpass=f=70,equalizer=f=240:t=q:w=0.9:g=-1.5,equalizer=f=2600:t=q:w=0.9:g=1.8,deesser=i=0.22:m=0.4:f=0.45,acompressor=threshold=0.16:ratio=1.8:attack=18:release=105,loudnorm=I=-15:TP=-1.8:LRA=7",
            "-ar", "48000", str(mastered)
        ], check=True)
        verify_master(mastered, duration)
        mastered.replace(output)
    (ROOT / "src/timeline.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"Prepared {duration:.2f} seconds of narration.")


if __name__ == "__main__":
    import sys
    prepare(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "script.json")
