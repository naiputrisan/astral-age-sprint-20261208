# astral-age-sprint-20261208

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/naiputrisan/astral-age-sprint-20261208/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/naiputrisan/astral-age-sprint-20261208/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A fully procedural 60-second vertical pilot for an 80s New Age space-magic fantasy series. A Python program renders every frame itself — seeded value-noise nebulae, parallax starfields, fake-chrome geometry, glowing geometric sigils and an original character, the Hooded Traveller with a star-topped staff, who appears beneath a self-drawing sigil in the opening shot, crosses a starlit ridge under a ringed planet, and returns for the finale. The soundtrack is equally homemade: layered synth pads over an A-minor progression, a pentatonic arpeggio through a feedback delay, chord-change bells and a filtered noise wash, all synthesized in numpy. No clips, no samples, no borrowed art or music — everything on screen and in the speakers is computed by the code in this repository. `video.mp4` (720×1280, 24 fps, exactly 60.0 s, 6.2 MiB, H.264 + AAC) is committed at the root; `keyframes.jpg` (1004×886, the sheet the judge sees) is the 8-still sheet of that exact video, made with the competition's own ffmpeg commands; `main.py` is the standard-library entrypoint that hands the sheet in. The five shots: (1) a golden sigil draws itself over a magenta nebula as the Traveller fades in; (2) chrome rings, pyramids and diamonds drift over a teal nebula above a glowing horizon grid; (3) a crystal garden under three rotating sigils; (4) the Traveller crosses a ridge beneath a ringed planet, staff raised; (5) the opening composition returns — Traveller centred, the sigil complete and swelling with light.

## Run it

```sh
pip install numpy pillow   # plus ffmpeg on PATH
python3 build_video.py     # renders the frames, synthesizes the audio, writes video.mp4
python3 main.py            # copies keyframes.jpg to /output/entry.png and prints its path
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=yrjfqw9z&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
