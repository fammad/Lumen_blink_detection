# Design decisions extracted from the Lumen design journal

Source: `archive/DEVLOG.md` in the Lumen repository, 16 dated entries, 5 April to 5 July 2026.
Extracted with AI assistance (Claude) and checked against the journal. Each row gives the journal date.
"Used in" refers to the sections of the DH2632 course paper (Mammadov, 2026).

| # | Date | Decision | Reason given in the journal | Used in |
|---|------|----------|-----------------------------|---------|
| 1 | Apr 21 | Count a blink only when **both** eyes are below the EAR threshold | Averaging both eyes counted head turns as blinks; both-eyes also filters winks | Lumen, F6 |
| 2 | Apr 21 | Require 3 open frames before a reopen is confirmed | Squinting oscillated around the threshold and was counted as several blinks | Lumen |
| 3 | Apr 23 | Design for a working distance of 60–80 cm | Detection degraded beyond about 120 cm in low light and 150 cm in daylight | (context) |
| 4 | Apr 28 | Start the personal reference at 15 blinks/min | Reference is meaningful from the first sample (literature at-rest rate) | Lumen |
| 5 | Apr 28 | Floor of 7 blinks/min under the reference | Without it, sustained low blinking pulls the reference down and becomes "normal" | Lumen |
| 6 | Apr 28 | Reject blending a calibration baseline with the rolling rate | Any weighted average with a low recent rate reintroduces the drift problem | (context) |
| 7 | Apr 29–30 | Focus time saturates at 20 min and alone cannot trigger BREAK | Separate duration from strain; "time is a concern, not a sentence"; 20-20-20 rule | Lumen |
| 8 | Apr 30 | A break resets the focus clock only, not blink strain | A break addresses time, not physiology; the baseline "doesn't reset to optimism" | (context) |
| 9 | May 1 | Retune colours to warm white / orange / deep red / green, raise brightness floors | First palette too saturated; colours must stay readable in ambient light | F2 |
| 10 | May 1, May 13 | Compress the BREAK brightness range so the dome withdraws | Keep BREAK in line with negotiated interruption (McFarlane) instead of growing louder | Lumen |
| 11 | May 4 | PAUSED: user tap stops sensing, flat grey light | Not stated (user-initiated by design) | Lumen, F3 |
| 12 | May 4 | BREATHING: 4-7-8 exercise on hold, full brightness range | Maximum contrast for the inhale/exhale cue | Lumen |
| 13 | May 7–10 | Face absent for 30 s counts as a break | Not stated (absence treated as a break) | (context) |
| 14 | May 13 | CALM: warm white, slow cycle (5 s demo, 8 s real use) | "Feels natural, non-intrusive"; does not compete with focus | F1 |
| 15 | May 13 | ATTENTION: amber with a faster 4 s cycle | Orange reads more distinctly as "pay attention" than white | F2 |
| 16 | May 13 | Symmetric breathing as the default calm pattern | Symmetric felt most natural; asymmetric noticeable but not distracting; jitter possibly anxiety-inducing | F1 |
| 17 | May 13 | Breathing light never goes dark (35% floor), small wobble during hold | Signals "stay here" without looking frozen | Lumen |
| 18 | May 13 | Discard button presses of 500–999 ms | Ambiguous gesture | (context) |
| 19 | Jul 5 | Tap = pause, hold = breathing that ends itself after 2 cycles | The earlier tap-to-cycle-states only existed because there was no automatic pipeline yet | Lumen, F3 |
| 20 | Jul 5 | System runs normally without the dome connected | Hardware optional, the vision loop must not crash | (context) |

## Critique session notes (15 May), mapped to findings

| Note in the journal (paraphrased) | Finding |
|---|---|
| Everyone preferred the symmetric breathing pattern; others felt unnatural | F1 |
| Most said colour plus fast pace is extra noticeable; a slow (~5 s) brightness change without colour is enough | F2 |
| Red/green read as traffic signals (reported in the later demo abstract) | F2 |
| The red state needs an option to defer, or it is no different from a pop-up | F3 |
| Wanted to put a hand on it to breathe, squeeze it to dismiss | F3 |
| Wanted to disable tracking for privacy or while watching a film | F3 |
| "Feels like a living organism that sits on the table" | F4 |
| Asked for personalisation (author's account, not in the journal) | F4 |
| A movable companion the user can take along (journal); placing it anywhere without cables (author's account) | F5 |
| Brightness should adapt to room light (light sensor) | Future work |
| Facial expression and posture as further signals of tiredness | (not used) |

## Notes
- 18 of the 20 decisions have a reason written in the journal; rows 11 and 13 do not.
- The journal has no entries between 13 May and 5 July 2026.
- During the 15 May session the dome was switched by hand (Wizard of Oz); the blink signal first drove it automatically on 5 July.
