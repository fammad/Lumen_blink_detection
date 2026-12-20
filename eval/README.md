# Blink detection evaluation (December 2026)

Scripts used for the sensing check in the DH2632 course paper. They were written with AI
assistance (Claude, Anthropic) and use the same blink rule as `main.py`
(EAR < 0.21 on both eyes for 2 frames, 3 open frames to confirm the reopen).

| Script | What it does |
|---|---|
| `blink_session.py` | Guided session: 6 conditions x 30 cued blinks (tone + flash every 4 s), then a video review of every missed cue and every extra detection. Writes `summary.csv` and LaTeX table rows. |
| `head_yaw.py` | Estimates head yaw per frame from a recorded run (MediaPipe landmarks + OpenCV solvePnP) and relates it to hits and misses. |

Run from the repository root:

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install "mediapipe==0.10.21" "opencv-contrib-python==4.11.0.86" "numpy<2" pyserial matplotlib
python eval/blink_session.py
python eval/head_yaw.py eval_runs/<session>/<run folder>
```

Recordings are saved to `eval_runs/`, which is git-ignored because the videos show faces.
