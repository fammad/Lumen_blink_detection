# Blink detection check, December 2026

Run on 20 December 2026 with `eval/blink_session.py`. One participant (the author),
MacBook Pro built-in camera at 1920x1080 (measured ~30 fps), MediaPipe 0.10.21,
same blink rule as `main.py`. Each condition: 30 cues (tone + screen flash every 4 s),
a cue counts as detected if a blink is detected within 2 s. Every missed cue and every
detection without a cue was checked in a slow-motion replay of the recording.
Distances measured with a tape measure.

| Lighting | Distance | Head | Cues detected | Missed | False detections | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|
| Bright light facing user | 1.0 m | still | 30 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| Bright light facing user | 1.5 m | still | 30 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| Bright light facing user | 2.0 m | still | 30 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| Desk lamp only, dim room | 1.5 m | still | 30 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| Desk lamp only, dim room | 2.0 m | still | 30 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| Bright light facing user | 1.0 m | turning | 18 | 12 | 0 | 1.00 | 0.60 | 0.75 |

Natural blinks between cues that were detected and confirmed real in the review:
2, 1, 2, 1, 0 and 7 (same row order). Pooled over all runs: precision 1.00, recall 0.93, F1 0.97.

## Head turns

Head yaw was estimated afterwards from the video with `eval/head_yaw.py`
(0.5 s median filter). Turns peaked at about 59° left and 63° right; the head was turned
more than 45° for 42% of the run.

| Peak head yaw in the 2 s after the cue | Cues detected |
|---|---|
| under 45° | 12 / 12 |
| 45–55° | 5 / 10 |
| over 55° | 1 / 8 |

In all 12 misses the eye nearer the camera closed clearly (EAR about 0.02–0.12) while the
turned-away eye stayed above the 0.21 threshold (EAR about 0.23–0.63): it looks narrower in
the image, which raises its EAR, so the both-eyes rule never fires. Replaying the recorded EAR
values with an either-eye rule finds all 30 cued blinks in this run, but adds 18 unverified
extra detections across all runs.

## Limitations

One person, one camera, one session, self-labelled. Cued blinks are deliberate and likely easier
to detect than spontaneous ones, so these numbers describe detection of clear blinks, not the
accuracy of the blink *rate* during real work.
