"""Astral Age Sprint -- original synthesized soundtrack.

A 60 second New Age synth track built from first principles in numpy:
slow-attack layered pads over an A-minor progression, a gentle pentatonic
arpeggio through a feedback delay, a soft filtered noise wash and a deep
sub pulse.  No samples, no external files -- every waveform is computed.
Written as a 16-bit WAV with the standard library only.
"""

import math
import wave

import numpy as np

SR = 22050
DURATION = 60.0
N = int(SR * DURATION)

# chord roots (Hz) -- A minor journey: Am(add9) Fmaj7 Cmaj7 G6 Am(add9) Fmaj7
CHORDS = [
    [110.00, 220.00, 261.63, 329.63, 493.88],   # A2 A3 C4 E4 B4
    [87.31, 174.61, 220.00, 261.63, 329.63],    # F2 F3 A3 C4 E4
    [130.81, 196.00, 261.63, 329.63, 392.00],   # C3 G3 C4 E4 G4
    [98.00, 196.00, 246.94, 293.66, 329.63],    # G2 G3 B3 D4 E4
    [110.00, 220.00, 261.63, 329.63, 493.88],   # Am(add9)
    [87.31, 174.61, 220.00, 349.23, 440.00],    # Fmaj7 colour
]
CHORD_LEN = DURATION / len(CHORDS)  # 10 s each

ARP_NOTES = [440.00, 523.25, 659.25, 783.99, 659.25, 587.33,
             523.25, 659.25, 880.00, 783.99, 659.25, 523.25]


def pad(freqs, start, length):
    """One pad chord: detuned triangle-ish voices, slow attack/release."""
    n = int(length * SR)
    t = np.arange(n) / SR
    env = np.minimum(1.0, t / 3.2) * np.minimum(1.0, (length - t) / 3.2)
    env = env ** 1.5
    sig = np.zeros(n)
    for f in freqs:
        for detune, gain in ((1.0, 0.50), (1.003, 0.28), (0.5, 0.22)):
            ph = 2 * np.pi * f * detune * t
            voice = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)
            # slow shimmering tremolo, different per voice
            voice *= 0.82 + 0.18 * np.sin(2 * np.pi * 0.07 * t + f)
            sig += gain * voice
    return start, sig * env * 0.16


def arpeggio():
    """Pentatonic plucks, one every 0.75 s, through a feedback delay."""
    dry = np.zeros(N)
    step = 0.75
    for k in range(int(DURATION / step)):
        f = ARP_NOTES[k % len(ARP_NOTES)]
        start = int(k * step * SR)
        n = int(1.6 * SR)
        if start + n > N:
            n = N - start
        t = np.arange(n) / SR
        env = np.exp(-t * 2.6) * np.minimum(1.0, t / 0.012)
        note = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t)) * env
        # the melody blooms in after the opening and rests before the finale
        tt = k * step
        gate = (0.25 + 0.75 * min(1.0, max(0.0, (tt - 5) / 8))) * \
               (1.0 if tt < 52 else max(0.0, (60 - tt) / 8))
        dry[start:start + n] += note * 0.20 * gate
    # simple feedback delay, 0.375 s, for space
    wet = dry.copy()
    d = int(0.375 * SR)
    for i in range(d, N):
        wet[i] += 0.34 * wet[i - d]
    return wet


def noise_wash():
    r = np.random.default_rng(4242)
    white = r.standard_normal(N).astype(np.float32)
    # one-pole lowpass swept slowly = breathing ocean of air
    out = np.zeros(N)
    state = 0.0
    for i in range(N):
        a = 0.0016 + 0.0012 * (0.5 + 0.5 * math.sin(2 * math.pi * i / SR / 17.0))
        state += a * (white[i] - state)
        out[i] = state
    env = np.minimum(1.0, np.arange(N) / SR / 6.0)
    env *= np.minimum(1.0, (DURATION - np.arange(N) / SR) / 5.0)
    return out * env * 2.6


def sub_pulse():
    t = np.arange(N) / SR
    beat = (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t)) ** 6
    return np.sin(2 * np.pi * 55.0 * t) * beat * 0.10


def chord_chimes():
    """A soft bell strike at each chord change, marking the journey."""
    out = np.zeros(N)
    bell_freqs = [880.00, 659.25, 783.99, 987.77, 880.00, 1046.50]
    for i, f in enumerate(bell_freqs):
        start = int(i * CHORD_LEN * SR)
        n = int(2.8 * SR)
        if start + n > N:
            n = N - start
        t = np.arange(n) / SR
        env = np.exp(-t * 1.9) * np.minimum(1.0, t / 0.008)
        tone = (np.sin(2 * np.pi * f * t)
                + 0.45 * np.sin(2 * np.pi * f * 2.76 * t)
                + 0.18 * np.sin(2 * np.pi * f * 5.4 * t)) * env
        out[start:start + n] += tone * 0.07
    return out


def render(path="audio.wav"):
    mix = np.zeros(N)
    for i, chord in enumerate(CHORDS):
        start, sig = pad(chord, int(i * CHORD_LEN * SR), CHORD_LEN + 3.0)
        end = min(N, start + len(sig))
        mix[start:end] += sig[:end - start]
    mix += arpeggio()
    mix += chord_chimes()
    mix += noise_wash()
    mix += sub_pulse()
    # master fades and a soft tanh glue
    t = np.arange(N) / SR
    mix *= np.minimum(1.0, t / 1.2) * np.minimum(1.0, (DURATION - t) / 2.5 + 0.15)
    mix = np.tanh(mix * 1.15) * 0.85
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return path


if __name__ == "__main__":
    print(render())
