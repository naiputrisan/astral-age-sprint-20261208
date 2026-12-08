"""make.fun entrypoint: hand in the keyframe sheet of the video.

Copies keyframes.jpg (the 8-still sheet of video.mp4, made with the exact
ffmpeg commands in the competition rules) to the output directory as
entry.png and prints its path.  Standard library only.
"""

import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(os.path.join(here, "keyframes.jpg"), out)
    print(out)


if __name__ == "__main__":
    main()
