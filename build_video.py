"""Build the finished video: render frames, synthesize audio, mux.

Run:  python3 build_video.py
Writes video.mp4 next to this file and prints its path.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import audio  # noqa: E402
import generate  # noqa: E402


def main():
    silent = generate.main()
    wav = audio.render(os.path.join(HERE, "audio.wav"))
    out = os.path.join(HERE, "video.mp4")
    cmd = ["/usr/bin/ffmpeg", "-v", "error", "-y",
           "-i", os.path.join(HERE, silent), "-i", wav,
           "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
           "-shortest", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    os.remove(os.path.join(HERE, silent))
    os.remove(wav)
    size_mb = os.path.getsize(out) / (1024 * 1024)
    print(f"{out} ({size_mb:.1f} MiB)")
    return out


if __name__ == "__main__":
    main()
