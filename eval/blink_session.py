"""
blink_session.py: the full Lumen blink test in one guided session.

Runs all six conditions in a fixed order, tells you exactly how to set up each
one, then lets you review the unclear moments at the end. One command:

    python eval/blink_session.py      (from the repository root)

Before you start (5 minutes):
  - Tape marks on the floor at 1.0 m, 1.5 m and 2.0 m from the laptop camera
    (measured to where your eyes will be).
  - Two sticky notes for the head-turn run: 1.0 m to the LEFT and 1.0 m to the
    RIGHT of the laptop camera, at camera height. Seen from the 1.0 m mark,
    each note is 45 degrees to the side.
  - A desk lamp ready. Sound on (each blink cue also plays a tone).
  - Glasses: wear them for every run or for none.
  - Do the daylight runs around midday, when it is light outside.

During each run
  A tone plays and the screen flashes BLINK every 4 s, 30 times (2 min).
  Blink once on each tone. Blink naturally in between, don't hold it in.
  Late, double or missed blinks are fine: you sort them out in the review.

Review at the end
  1. Flashes where nothing was detected:  did you blink before the bar ended?
       Y = yes, I blinked (the detector missed it)
       N = no, I missed the cue (this flash is dropped, not held against the detector)
  2. Detections that were not right after a flash:  was it a real blink?
       Y = yes, a real blink (late, double or natural)
       N = no, nothing happened (false detection)
  U = can't tell, R = replay, for both.

Scores per condition
  Recall    = flashes with a detected blink / flashes where you did blink
  Precision = detections that were real blinks / all judged detections
  F1        from both. Detector rule is the same as main.py.

If you quit halfway:  python eval/blink_session.py --resume eval_runs/<session folder>
"""

import argparse
import csv
import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # repo root, for core/

from core.blink_detector import calculate_ear, LEFT_EYE, RIGHT_EYE

# Same constants as main.py. Change them there and here together.
EAR_THRESHOLD = 0.21
CONSEC_FRAMES = 2
CONSEC_OPEN = 3

CUES = 30
INTERVAL = 4.0          # s between cues
WINDOW = 2.0            # a blink must finish within this many s after the cue
COUNTDOWN = 5.0
TONE = "/System/Library/Sounds/Tink.aiff"   # macOS system sound

DAYLIGHT = ["Curtains open. Ceiling light and desk lamp OFF.",
            "Window light should reach your face (window beside or",
            "behind the laptop, not behind you)."]
LAMP = ["Curtains closed (or dark outside). Ceiling light OFF.",
        "Only the desk lamp ON, next to the laptop, pointed at the",
        "desk or wall, not straight into your eyes."]
STILL = ["Look at the screen. Head still, normal sitting posture."]

CONDITIONS = [
    dict(label="daylight_1.0m", distance=1.0, light="daylight", head="still", setup=DAYLIGHT + STILL),
    dict(label="daylight_1.0m_turns", distance=1.0, light="daylight", head="turns 45 deg",
         setup=DAYLIGHT + [
             "Head turns: keep turning your HEAD (not only eyes) slowly:",
             "screen -> left note -> screen -> right note -> screen ...",
             "about 2 s per move, without stopping, the whole run.",
             "You won't always see the flash: blink on the TONE."]),
    dict(label="daylight_1.5m", distance=1.5, light="daylight", head="still", setup=DAYLIGHT + STILL),
    dict(label="daylight_2.0m", distance=2.0, light="daylight", head="still", setup=DAYLIGHT + STILL),
    dict(label="lamp_1.5m", distance=1.5, light="desk lamp only", head="still", setup=LAMP + STILL),
    dict(label="lamp_2.0m", distance=2.0, light="desk lamp only", head="still", setup=LAMP + STILL),
]

WHITE, GREEN, ORANGE, YELLOW, GREY = (255, 255, 255), (0, 220, 0), (0, 165, 255), (0, 255, 255), (170, 170, 170)


# ================================================================ helpers
def beep():
    try:
        subprocess.Popen(["afplay", TONE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        print("\a", end="", flush=True)


def panel(cv2, img, x, y, w, h, alpha=0.65):
    over = img.copy()
    cv2.rectangle(over, (x, y), (x + w, y + h), (15, 15, 15), -1)
    cv2.addWeighted(over, alpha, img, 1 - alpha, 0, img)


def lines(cv2, img, rows, x, y, scale=1.1, gap=55, color=WHITE, thick=3):
    for i, r in enumerate(rows):
        cv2.putText(img, r, (x, y + i * gap), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick)


def match(cues, detections, window):
    used, flags, lat = set(), [], []
    for c in cues:
        hit = next((i for i, t in enumerate(detections) if i not in used and c <= t <= c + window), None)
        flags.append(hit is not None)
        if hit is not None:
            used.add(hit)
            lat.append(detections[hit] - c)
    return flags, [i for i in range(len(detections)) if i not in used], lat


def score(raw, miss_ans, extra_ans):
    tp = sum(raw["matched"])
    missed_real = sum(a == "y" for a in miss_ans.values())
    dropped = sum(a == "n" for a in miss_ans.values())
    miss_unsure = sum(a == "u" for a in miss_ans.values())
    natural = sum(a == "y" for a in extra_ans.values())
    false = sum(a == "n" for a in extra_ans.values())
    extra_unsure = sum(a == "u" for a in extra_ans.values())
    blinked = tp + missed_real
    judged = len(raw["detections"]) - extra_unsure
    recall = tp / blinked if blinked else 0.0
    precision = (tp + natural) / judged if judged else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    lat = sorted(raw["latencies"])
    return dict(flashes=len(raw["cues"]), detected_on_flash=tp, detector_missed=missed_real,
                flashes_dropped_user_missed=dropped, missed_unsure=miss_unsure,
                detections_total=len(raw["detections"]), other_real_blinks_detected=natural,
                false_detections=false, extra_unsure=extra_unsure,
                precision=round(precision, 3), recall=round(recall, 3), f1=round(f1, 3),
                median_latency_s=round(lat[len(lat) // 2], 3) if lat else None)


# ================================================================ one condition
def run_condition(cv2, cap, mesh, cond, idx, total, out, fw, fh):
    """Returns 'done', 'quit'. Writes raw.json, frames.csv, video.mp4 into out."""
    vw, vh = fw // 2, fh // 2
    phase = "ready"
    writer = ff = fcsv = None
    consec_below = consec_above = 0
    is_closed = False
    cues, det = [], []
    cue_times, nxt = [], 0
    t0 = end_time = rec_start = None
    n_rec = no_face = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            return "quit"
        now = time.time()
        res = mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        face = bool(res.multi_face_landmarks)
        le = re = None
        if face:
            lm = res.multi_face_landmarks[0].landmark
            le = calculate_ear(lm, LEFT_EYE, fw, fh)
            re = calculate_ear(lm, RIGHT_EYE, fw, fh)

        if phase == "countdown" and now >= t0:
            phase = "test"
        if phase in ("countdown", "test"):
            if phase == "test":
                if nxt < len(cue_times) and now >= cue_times[nxt]:
                    cues.append(now)
                    nxt += 1
                    beep()
                if face:
                    if le < EAR_THRESHOLD and re < EAR_THRESHOLD:
                        consec_above = 0
                        consec_below += 1
                        if consec_below >= CONSEC_FRAMES:
                            is_closed = True
                    else:
                        consec_above += 1
                        if consec_above >= CONSEC_OPEN:
                            if is_closed:
                                det.append(now)
                            is_closed = False
                            consec_below = 0
                else:
                    no_face += 1
            writer.write(cv2.resize(frame, (vw, vh)))
            fcsv.writerow([f"{now:.4f}", phase, f"{le:.4f}" if le is not None else "",
                           f"{re:.4f}" if re is not None else "", int(face)])
            n_rec += 1

        view = frame.copy()
        if phase == "ready":
            rows = ([f"Run {idx}/{total}:  {cond['label']}", "",
                     f"1. Sit on the {cond['distance']:.1f} m tape mark.",
                     f"2. Light: {cond['light']}"] +
                    ["     " + s for s in cond["setup"]] +
                    ["", "Blink once on each tone/flash. Natural blinks are fine.",
                     "Press S to start.   Q = quit session (you can resume)."])
            panel(cv2, view, 30, 30, fw - 60, 70 + len(rows) * 58)
            lines(cv2, view, rows, 70, 100, scale=1.15, gap=58)
            cv2.putText(view, "FACE OK" if face else "NO FACE: move into view", (70, fh - 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 2, GREEN if face else ORANGE, 6)
        elif phase == "countdown":
            cv2.putText(view, f"{t0 - now:.0f}", (fw // 2 - 60, fh // 2 + 60), cv2.FONT_HERSHEY_SIMPLEX, 6, WHITE, 14)
            cv2.putText(view, f"{cond['label']}: get ready, blink on each tone", (60, fh - 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.6, WHITE, 4)
        else:
            if cues and now - cues[-1] < 0.4:
                cv2.rectangle(view, (0, 0), (fw - 1, fh - 1), YELLOW, 60)
                cv2.putText(view, "BLINK", (fw // 2 - 260, fh // 2), cv2.FONT_HERSHEY_SIMPLEX, 5, YELLOW, 12)
            # Detected count hidden on purpose: seeing a miss tempts you to blink again.
            cv2.putText(view, f"Run {idx}/{total}  {cond['label']}   cue {len(cues)}/{CUES}", (40, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.5, WHITE, 3)
            if not face:
                cv2.putText(view, "NO FACE", (40, 150), cv2.FONT_HERSHEY_SIMPLEX, 2, ORANGE, 6)
        cv2.imshow("Lumen blink session", cv2.resize(view, (vw, vh)))

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            if writer is not None:
                writer.release()
                ff.close()
            return "quit"
        if key == ord("s") and phase == "ready":
            out.mkdir(parents=True, exist_ok=True)
            phase = "countdown"
            t0 = now + COUNTDOWN
            cue_times = [t0 + 1.0 + i * INTERVAL for i in range(CUES)]
            end_time = cue_times[-1] + WINDOW + 1.0
            writer = cv2.VideoWriter(str(out / "video.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 30, (vw, vh))
            ff = open(out / "frames.csv", "w", newline="")
            fcsv = csv.writer(ff)
            fcsv.writerow(["t", "phase", "left_ear", "right_ear", "face"])
            rec_start = now
        if phase == "test" and now >= end_time:
            break

    writer.release()
    ff.close()
    flags, extra, lat = match(cues, det, WINDOW)
    raw = dict(label=cond["label"], distance_m=cond["distance"], light=cond["light"], head=cond["head"],
               started=datetime.fromtimestamp(rec_start).isoformat(timespec="seconds"),
               cues=cues, detections=det, matched=flags, extra=extra, latencies=lat,
               fps_measured=round(n_rec / (time.time() - rec_start), 1), frames_without_face=no_face,
               frame_size=[fw, fh], interval_s=INTERVAL, window_s=WINDOW,
               ear_threshold=EAR_THRESHOLD, consec_frames=CONSEC_FRAMES, consec_open=CONSEC_OPEN)
    (out / "raw.json").write_text(json.dumps(raw, indent=2))
    return "done"


def between_screen(cv2, cap, fw, fh, title, rows):
    """Camera preview with a message. Returns the key pressed (n/r/q)."""
    while True:
        ok, frame = cap.read()
        if not ok:
            return "q"
        view = frame.copy()
        panel(cv2, view, 30, 30, fw - 60, 120 + len(rows) * 58)
        lines(cv2, view, [title], 70, 100, scale=1.5, thick=4, color=GREEN)
        lines(cv2, view, rows, 70, 175, scale=1.15, gap=58)
        cv2.imshow("Lumen blink session", cv2.resize(view, (fw // 2, fh // 2)))
        k = cv2.waitKey(1) & 0xFF
        if k in (ord("n"), ord("r"), ord("q")):
            return chr(k)


# ================================================================ review
def review_run(cv2, out, idx, total):
    raw = json.loads((out / "raw.json").read_text())
    with open(out / "frames.csv") as f:
        times = [float(r["t"]) for r in csv.DictReader(f)]

    def fidx(t):
        lo, hi = 0, len(times) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            lo, hi = (mid + 1, hi) if times[mid] < t else (lo, mid)
        return lo

    t_first = raw["cues"][0]
    items = [("miss", i, raw["cues"][i]) for i, m in enumerate(raw["matched"]) if not m]
    items += [("extra", i, raw["detections"][i]) for i in raw["extra"]]
    vid = cv2.VideoCapture(str(out / "video.mp4"))
    miss_ans, extra_ans = {}, {}

    for n, (kind, i, t) in enumerate(items, 1):
        if kind == "miss":
            a, b = fidx(t - 0.3), fidx(t + WINDOW)
            q = ["Flash with NO blink detected. Did you blink before the bar ends?",
                 "Y = yes, I blinked     N = no, I missed the cue     U = can't tell     R = replay"]
            mark = fidx(t)
        else:
            a, b = fidx(t - 1.2), fidx(t + 0.4)
            q = ["Blink detected here (not right after a flash). Was it a real blink?",
                 "Y = yes, real blink     N = no, nothing happened     U = can't tell     R = replay"]
            mark = None
        ans = None
        while ans is None:
            vid.set(cv2.CAP_PROP_POS_FRAMES, a)
            clip = []
            for _ in range(b - a + 1):
                ok, fr = vid.read()
                if not ok:
                    break
                clip.append(fr)
            replay = False
            for k, fr in enumerate(clip):
                v = fr.copy()
                h, w = v.shape[:2]
                panel(cv2, v, 8, 8, w - 16, 150)
                lines(cv2, v, [f"Review run {idx}/{total} {raw['label']}   item {n}/{len(items)}   "
                               f"({t - t_first:.1f} s into run)"] + q, 20, 45, scale=0.62, gap=40, thick=2)
                if mark is not None and abs((a + k) - mark) <= 4:
                    cv2.putText(v, "FLASH", (w // 2 - 70, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.6, YELLOW, 4)
                bar = int((w - 40) * k / max(1, len(clip) - 1))
                cv2.rectangle(v, (20, h - 30), (20 + bar, h - 18), YELLOW, -1)
                cv2.imshow("Lumen blink review", v)
                key = cv2.waitKey(66) & 0xFF          # half speed
                if key in (ord("y"), ord("n"), ord("u")):
                    ans = chr(key)
                    break
                if key == ord("r"):
                    replay = True
                    break
            if ans is None and not replay:
                key = cv2.waitKey(0) & 0xFF
                if key in (ord("y"), ord("n"), ord("u")):
                    ans = chr(key)
        (miss_ans if kind == "miss" else extra_ans)[i] = ans
    vid.release()

    sc = score(raw, miss_ans, extra_ans)
    summary = dict(label=raw["label"], distance_m=raw["distance_m"], light=raw["light"], head=raw["head"],
                   started=raw["started"], **sc, fps_measured=raw["fps_measured"],
                   frames_without_face=raw["frames_without_face"], frame_size=raw["frame_size"],
                   interval_s=raw["interval_s"], window_s=raw["window_s"], ear_threshold=raw["ear_threshold"],
                   consec_frames=raw["consec_frames"], consec_open=raw["consec_open"])
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    lab = {"y": "yes", "n": "no", "u": "unsure"}
    with open(out / "events.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_from_first_cue_s", "type", "result"])
        for i, (t, m) in enumerate(zip(raw["cues"], raw["matched"])):
            w.writerow([f"{t - t_first:.3f}", "cue", "detected" if m else f"missed, user blinked: {lab[miss_ans[i]]}"])
        for i, t in enumerate(raw["detections"]):
            w.writerow([f"{t - t_first:.3f}", "detection",
                        "on_cue" if i not in extra_ans else f"extra, real blink: {lab[extra_ans[i]]}"])
    return summary


def write_tables(session, summaries):
    keys = ["label", "distance_m", "light", "head", "flashes", "detected_on_flash", "detector_missed",
            "flashes_dropped_user_missed", "other_real_blinks_detected", "false_detections",
            "missed_unsure", "extra_unsure", "precision", "recall", "f1", "median_latency_s",
            "fps_measured", "frames_without_face", "started"]
    with open(session / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(summaries)
    tex = ["% light & distance & head & cues used & TP & FN & FP & P & R & F1"]
    for s in summaries:
        used = s["detected_on_flash"] + s["detector_missed"]
        tex.append(f"{s['light']} & {s['distance_m']:.1f} m & {s['head']} & {used} & {s['detected_on_flash']} & "
                   f"{s['detector_missed']} & {s['false_detections']} & {s['precision']:.2f} & "
                   f"{s['recall']:.2f} & {s['f1']:.2f} \\\\")
    tp = sum(s["detected_on_flash"] for s in summaries)
    fn = sum(s["detector_missed"] for s in summaries)
    real = tp + sum(s["other_real_blinks_detected"] for s in summaries)
    fp = sum(s["false_detections"] for s in summaries)
    p = real / (real + fp) if real + fp else 0
    r = tp / (tp + fn) if tp + fn else 0
    f1 = 2 * p * r / (p + r) if p + r else 0
    tex.append(f"% pooled: precision={p:.3f} recall={r:.3f} F1={f1:.3f}")
    (session / "table_rows.tex").write_text("\n".join(tex) + "\n")
    print("\n".join(tex))


# ================================================================ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--resume", metavar="SESSION_FOLDER", help="continue an unfinished session")
    ap.add_argument("--camera", type=int, default=0)
    args = ap.parse_args()

    import cv2
    import mediapipe as mp

    session = Path(args.resume) if args.resume else Path("eval_runs") / f"session_{datetime.now():%Y%m%d_%H%M}"
    session.mkdir(parents=True, exist_ok=True)
    print(f"Session folder: {session}")

    cap = cv2.VideoCapture(args.camera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_FPS, 60)
    fw, fh = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    mesh = mp.solutions.face_mesh.FaceMesh(max_num_faces=1, refine_landmarks=True,
                                           min_detection_confidence=0.5, min_tracking_confidence=0.5)

    total = len(CONDITIONS)
    k = 0
    while k < total:
        cond = CONDITIONS[k]
        out = session / f"{k + 1}_{cond['label']}"
        if (out / "raw.json").exists():
            k += 1
            continue
        if run_condition(cv2, cap, mesh, cond, k + 1, total, out, fw, fh) == "quit":
            print(f"Stopped. Resume with:  python eval/blink_session.py --resume {session}")
            cap.release()
            cv2.destroyAllWindows()
            return
        nxt = CONDITIONS[k + 1]["label"] if k + 1 < total else "the review"
        key = between_screen(cv2, cap, fw, fh, f"Run {k + 1}/{total} done: {cond['label']}",
                             [f"Next: {nxt}",
                              "N = next     R = redo this run (only if something went wrong)",
                              "Q = quit and resume later"])
        if key == "q":
            print(f"Stopped. Resume with:  python eval/blink_session.py --resume {session}")
            cap.release()
            cv2.destroyAllWindows()
            return
        if key == "r":
            (out / "raw.json").unlink()
            continue
        k += 1

    cap.release()
    cv2.destroyAllWindows()

    print("\nAll runs recorded. Review starts now.")
    summaries = []
    for k, cond in enumerate(CONDITIONS):
        out = session / f"{k + 1}_{cond['label']}"
        if (out / "summary.json").exists():
            summaries.append(json.loads((out / "summary.json").read_text()))
        else:
            summaries.append(review_run(cv2, out, k + 1, total))
    cv2.destroyAllWindows()
    write_tables(session, summaries)
    print(f"\nDone. Send me {session / 'summary.csv'}")


if __name__ == "__main__":
    main()
