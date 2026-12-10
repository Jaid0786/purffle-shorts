"""Generate and duck an original instrumental bed for a narrated reel."""
import subprocess
import wave

import numpy as np

MASTER = ("highpass=f=70,equalizer=f=250:t=q:w=1:g=-1.5,"
          "equalizer=f=2700:t=q:w=1:g=1.2,"
          "acompressor=threshold=0.16:ratio=1.7:attack=18:release=120")


def master_premium(raw, output, scenes, duration, fps):
    rate = 48000
    time = np.arange(round(rate * duration)) / rate
    bed = np.zeros_like(time)
    for frequency, amplitude in [(146.83, .043), (220, .021), (293.66, .018), (349.23, .014)]:
        bed += (amplitude * np.sin(2 * np.pi * frequency * time + .22 * np.sin(2 * np.pi * .27 * time))
                * (.47 + .48 * np.cos(2 * np.pi * .14 * time + .0012 * frequency)))
    bed *= np.minimum(time / .45, 1) * np.minimum(np.maximum(duration - time, 0) / .65, 1)
    for scene in scenes[1:]:
        offset = time - scene['start'] / fps
        mask = (offset >= 0) & (offset < .12)
        local = offset[mask]
        bed[mask] += .036 * np.sin(2 * np.pi * 620 * local) * np.sin(np.pi * local / .12)**2 * np.exp(-15 * local)
    sound = raw.with_name('bed.wav')
    with wave.open(str(sound), "wb") as output_wav:
        output_wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        output_wav.writeframes(np.int16(bed * 32767).tobytes())
    subprocess.run([
        'ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(raw), '-i', str(sound),
        '-filter_complex',
        f'[0:a]{MASTER},asplit=2[voice][det];'
        '[1:a][det]sidechaincompress=threshold=0.029:ratio=7:attack=13:release=280[bed];'
        '[voice][bed]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-15:TP=-1.8:LRA=6[out]',
        '-map', '[out]', '-ar', str(rate), '-t', f'{duration:.6f}', str(output),
    ], check=True)


def validate_premium(brief):
    """Reject incomplete source-backed premium briefs before narration or render."""
    from urllib.parse import urlsplit

    sources = set(brief.get('sources', []))
    if not sources or any(urlsplit(url).scheme != 'https' or not urlsplit(url).hostname for url in sources):
        raise ValueError('Premium briefs require valid HTTPS sources.')
    claims = brief.get('verified_claims', [])
    if not claims or any(not entry.get('claim') or entry.get('source') not in sources for entry in claims):
        raise ValueError('Supply verified claims and matching source URLs.')
    expected = ('question', 'ingest', 'chat', 'inspect', 'recap')
    if tuple(scene.get('visual') for scene in brief['scenes']) != expected:
        raise ValueError('Premium scenes need the complete demonstration sequence.')
    for scene in brief['scenes']:
        for phrase in scene['speech']:
            lines = phrase['caption'].splitlines()
            if not 1 <= len(lines) <= 2 or any(not line.strip() or len(line) > 37 for line in lines):
                raise ValueError('Premium captions must use one or two short lines.')
