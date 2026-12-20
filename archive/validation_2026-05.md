# Blink detection check, May 2026 (superseded)

First accuracy check, run on 2 May 2026 before the NordiCHI demo submission
(see `DEVLOG.md`, 2 May). Blinks were validated against a manual count; the
per-condition counts were not kept. MacBook Pro built-in camera, 1920x1080,
MediaPipe 0.10.14.

| Condition | Distance | F1 |
|---|---|---|
| Direct sunlight | 1.0 m | 1.00 |
| Direct sunlight | 1.5 m | 0.97 |
| Direct sunlight | 2.0 m | 0.85 |
| Sunlight + head turns (±45°) | 1.0 m | 0.92 |
| Table lamp only | 1.5 m | 0.91 |
| Table lamp only | 2.0 m | 0.57 |

Replaced by the December 2026 check in [`eval/results_2026-12.md`](../eval/results_2026-12.md),
which uses a fixed cue protocol, video review and recorded counts.
