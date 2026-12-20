"""
head_yaw.py: how far did you turn your head? Estimates head yaw (left/right
rotation) for every frame of a recorded run, and lines it up with the blink cues.

Usage (from the repo folder, venv active):
    python eval/head_yaw.py eval_runs/session_20261220_1900/2_daylight_1.0m_turns

Writes into that run folder:
    yaw_frames.csv   yaw per frame (degrees, + = your left, - = your right)
    yaw_cues.csv     per cue: hit/miss, median and peak yaw in the blink window
    yaw_plot.png     yaw over time with hits and misses marked

How: MediaPipe face landmarks + OpenCV solvePnP against a generic 3D face model.
Accuracy is roughly +-5-10 deg. Past about 60-70 deg one eye is hidden and the
landmarks become unreliable or the face is lost, so very large angles are
reported as "face lost" or are underestimated.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

# Generic 3D face model (arbitrary units, nose tip at origin)
MODEL = np.array([
    (0.0, 0.0, 0.0),           # 1   nose tip
    (0.0, -330.0, -65.0),      # 152 chin
    (-225.0, 170.0, -135.0),   # 33  left eye outer corner (image left)
    (225.0, 170.0, -135.0),    # 263 right eye outer corner
    (-150.0, -150.0, -125.0),  # 61  mouth left
    (150.0, -150.0, -125.0),   # 291 mouth right
], dtype=np.float64)
IDX = [1, 152, 33, 263, 61, 291]
WINDOW = 2.0


def yaw_from_points(pts2d, w, h):
    """Yaw in degrees from 6 image points (pixels). Positive = face turned toward image right."""
    import cv2
    f = float(w)
    cam = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]], dtype=np.float64)
    ok, rvec, _ = cv2.solvePnP(MODEL, pts2d.astype(np.float64), cam, np.zeros(4),
                               flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok:
        return None
    rot, _ = cv2.Rodrigues(rvec)
    # yaw = rotation about the vertical axis
    sy = np.sqrt(rot[0, 0] ** 2 + rot[1, 0] ** 2)
    return float(np.degrees(np.arctan2(-rot[2, 0], sy)))


def main(run):
    import cv2
    import mediapipe as mp

    run = Path(run)
    raw = json.loads((run / "raw.json").read_text())
    with open(run / "frames.csv") as f:
        times = [float(r["t"]) for r in csv.DictReader(f)]

    cap = cv2.VideoCapture(str(run / "video.mp4"))
    mesh = mp.solutions.face_mesh.FaceMesh(max_num_faces=1, refine_landmarks=True,
                                           min_detection_confidence=0.5, min_tracking_confidence=0.5)
    yaws = []
    n = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        res = mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        y = None
        if res.multi_face_landmarks:
            lm = res.multi_face_landmarks[0].landmark
            pts = np.array([(lm[i].x * w, lm[i].y * h) for i in IDX])
            y = yaw_from_points(pts, w, h)
            if y is not None:
                # Sign check with a simple cue: nose right of the eye-corner midpoint in the image
                # means the person turned to THEIR left (camera image is not mirrored).
                nose_x, mid_x = pts[0, 0], (pts[2, 0] + pts[3, 0]) / 2
                y = abs(y) if nose_x > mid_x else -abs(y)
        yaws.append(y)
        n += 1
        if n % 300 == 0:
            print(f"  {n} frames...")
    cap.release()

    m = min(len(yaws), len(times))
    times, yaws = times[:m], yaws[:m]
    with open(run / "yaw_frames.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["t", "yaw_deg"])
        for t, y in zip(times, yaws):
            wr.writerow([f"{t:.4f}", f"{y:.1f}" if y is not None else ""])

    t_arr = np.array(times)
    y_arr = np.array([np.nan if y is None else y for y in yaws])
    t_first = raw["cues"][0]
    rows = []
    for i, (c, hit) in enumerate(zip(raw["cues"], raw["matched"])):
        sel = (t_arr >= c) & (t_arr <= c + WINDOW)
        ys = y_arr[sel]
        lost = int(np.isnan(ys).sum())
        good = ys[~np.isnan(ys)]
        med = float(np.median(good)) if good.size else None
        peak = float(good[np.argmax(np.abs(good))]) if good.size else None
        rows.append(dict(cue=i + 1, t_s=round(c - t_first, 1), result="hit" if hit else "miss",
                         median_yaw=None if med is None else round(med, 1),
                         peak_yaw=None if peak is None else round(peak, 1), frames_face_lost=lost))
    with open(run / "yaw_cues.csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)

    test = (t_arr >= t_first) & (t_arr <= raw["cues"][-1] + WINDOW)
    yt = y_arr[test]
    valid = yt[~np.isnan(yt)]
    print(f"\n=== {raw['label']} ===")
    print(f"Face lost in {int(np.isnan(yt).sum())} of {yt.size} frames during the test")
    if valid.size:
        print(f"Largest turn measured: left {valid.max():.0f} deg, right {-valid.min():.0f} deg")
        for lim in (30, 45, 60):
            print(f"Time with |yaw| > {lim} deg: {100 * np.mean(np.abs(valid) > lim):.0f}%")
    hits = [r for r in rows if r["result"] == "hit" and r["peak_yaw"] is not None]
    misses = [r for r in rows if r["result"] == "miss" and r["peak_yaw"] is not None]
    if hits:
        print(f"Hits:   median |peak yaw| {np.median([abs(r['peak_yaw']) for r in hits]):.0f} deg (n={len(hits)})")
    if misses:
        print(f"Misses: median |peak yaw| {np.median([abs(r['peak_yaw']) for r in misses]):.0f} deg (n={len(misses)})")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 2.6))
        ax.plot(t_arr[test] - t_first, yt, color="#4a4a4a", lw=0.8)
        for r, c in zip(rows, raw["cues"]):
            ax.axvline(c - t_first, color="#2b7a3d" if r["result"] == "hit" else "#c0392b",
                       lw=1.2 if r["result"] == "miss" else 0.5, alpha=0.9 if r["result"] == "miss" else 0.35)
        ax.axhline(0, color="#bbbbbb", lw=0.6)
        ax.set_xlabel("time (s)")
        ax.set_ylabel("head yaw (deg)")
        ax.set_title("Head yaw during the head-turn run (green = blink detected, red = missed)", fontsize=9)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        fig.tight_layout()
        fig.savefig(run / "yaw_plot.png", dpi=200)
        print(f"Plot: {run / 'yaw_plot.png'}")
    except Exception as e:  # plotting is optional
        print("No plot:", e)
    print(f"Saved yaw_frames.csv and yaw_cues.csv in {run}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
