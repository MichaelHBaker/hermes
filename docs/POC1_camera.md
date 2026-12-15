# Proof of concept 1 - camera on the cover panel

Date: 2026-12-14. Goal: find out whether a camera looking at the typebars can tell which key
was struck, and whether shift can be seen. Not a final design: it fails the "operator can't
see it" objective, but is fully reversible.

## How to run (state at end of 2026-12-14)
Two pages share port 8000 on the Pi; run one at a time. Open http://hermes.local:8000 .
- `tools/live.py` - live typing: Calibrate (hands off, then type y u i o p h j k l n m), then
  type. Keeps `~/calib.json`, `~/rest.pgm`, and logs `~/trace.bin` (bar darkness) and
  `~/moves.bin` (carriage position), both restarted by Clear.
- `tools/stream.py` - aiming view with Record/Stop; clips in `~/clips/`.

Start (from the laptop), stop any running one first:

    scp tools/live.py hermes:live.py
    ssh hermes "pkill -f '[p]ython3 live'; pkill -f '[p]ython3 stream'"
    ssh hermes "nohup timeout 7200 python3 live.py >live.log 2>&1 </dev/null &"

Other scripts in `tools/` (`strikes*.py`, `track_bars.py`, `rounds.py`, `count_strokes.py`) are
one-off analyses of that day's clips; the clips are not in the repo.

## Setup (all attached with museum wax, nothing permanent)
- Camera 1 on the inside of the removable cover panel, looking at one half of the type basket
  (typebars at rest and as they swing to the platen), also seeing the basket movement caused
  by shift.
- A second camera, mounted symmetrically on the other side of the cover panel, would cover the
  other half. NOT part of the first test.
- Compute: Raspberry Pi Zero 2 W (40-pin header fitted).
- Power: piggy-back battery board under the Pi (Pi-branded, USB-C, ON/OFF and AUTO switches,
  pogo pins to the Pi's 5 V), with a MakerHawk 1000 mAh 3.7 V (3.7 Wh) LiPo soldered to it.
- Camera: ArduCam 12MP Camera Module 3 (autofocus) via a flat ribbon cable.

## Things to check before powering up (from robot 1 lessons)
- The Pi Zero header pins are cut off ON PURPOSE so the cover panel can close; no connections
  to the header pins are planned. (The dark marks in the photos are from that, not a fault.)
- Cover panel looks like painted metal: keep trimmed pin stubs, pogo pins and solder joints
  insulated from it (e.g. Kapton tape), and check the battery wires are not pinched on closing.
- Confirm the battery board really has an over-discharge cutoff; robot 1 destroyed a pack.
  Check the LiPo's own protection board too. Record the pack voltage the board cuts out at.
- The Pi Zero has ONE camera port: a second camera needs another Pi, a USB camera or a
  multiplexer.
- Camera Module 3 has a minimum focus distance (~10 cm); check it against the mounting distance.
- Frame rate: a fast typist hits keys faster than 30 fps can resolve; find out what rate the
  camera mode gives and whether typebars can be told apart.

## Bench results (2026-12-14)
- Boots on battery alone; no under-voltage flags. The Pi restarted once after `sudo poweroff` while
  still powered: after shutdown, switch the board OFF within about 15 s.
- Camera detected: imx708_wide (Camera Module 3 Wide). Modes: 1536x864 at 120 fps (cropped),
  2304x1296 at 56 fps, 4608x2592 at 14 fps.
- First far-half clip (45 s, 1152x648, H.264): typebar strikes are clearly visible by differencing
  against the resting image; the moving bar stands out from its neighbors. 7 strikes found in the
  first 13 s; 11 keys were requested (likely typing began before the camera did - not confirmed).
- Frame rate: asked 56 fps, got 43 fps (about a third of frame gaps doubled). To fix before
  testing fast typing.
- Mapping clip (75 s, each key typed twice): 23 movements found. Repeats matched each other
  clearly for the first three keys and the furthest bar (3/4); positions step outward in key
  order. Not yet every key: some pairs do not match - basket vibration adds noise to the
  difference image. Next: identify the bar from the rest position it leaves, not the whole diff.
- Resting-dot tracking (`tools/track_bars.py`) on the mapping clip, after removing basket shake:
  h j k l u i o p 9 each gave exactly 2 strikes on one bar of their own (18 of 18), in order
  (dot index 7 11 15 19 10 14 18 22 20). 0 and 3/4 (4 strikes) not resolved: only three brief
  movements of the outermost bar at the frame edge (43-44 s), beyond the tracked dots.
- So the camera position needs to show the far end of the basket fully.
- The carriage was LOCKED during the clips above (owner confirmed afterwards); with it locked some
  keys do not work. Likely reason 0 and 3/4 were not found - to confirm by retesting unlocked.
  Unlocked typing moves the carriage (bell, returns), which the tests so far have not included.
- Shift test (carriage unlocked): shift moves the basket (-21,-36) px in the 1152x648 picture and
  holds; all three holds detected by template matching, under 2 px otherwise. Strikes are visible
  in both positions, and 3/4 now strikes. BUT these strikes last only a frame or few (earlier ones
  ~1/3 s), so resting-dot tracking caught only some. Next: detect from the bar shafts, and find
  the dot row automatically (the camera had moved between clips).
- Frame rate test, 1536x864 sensor mode, 120 fps requested (10 s each), average achieved:
  H.264 1152x648: 60 | 768x432: 80 | 640x360: 83 | 512x288: 88.
  No encoding (YUV to /dev/null): 1152x648: 75 | 640x360: 91. 120 fps not reached; frame gaps
  are uneven. Cropped view not yet checked on the typebars (camera was off the typewriter).
- BETTER METHOD (owner's idea): watch the dark area each shaft leaves (`tools/strikes_stripes.py`).
  Mapping clip: 18 of 18 named consistently (9 keys x 2), winner far ahead of the next stripe,
  quiet frames near zero. Shift clip: all strikes detected, 0 and 3/4 named consistently, but the
  1-2 frame h/H strikes are not yet named consistently. Next: higher frame rate, retest.
- 1536x864 mode at 768x432 sustained 79 fps for 30 s (worst gap 25 ms). First typing clip at this
  rate is inconclusive: movement only in the first 6 s. Narrower view cuts off the outermost bars
  and most h/j shafts sit at the top edge, so the stripe mask needs refitting or the camera re-aim.
- First recordings with the page buttons (81 fps, `tools/rounds.py`): h, j, 3/4 map to the same
  stripe in two separate recordings; group order in the last one (h j 3/4 h j 3/4) all correct,
  runner-up stripe far behind. NOT solved: counting repeats of one key - darkness overlaps between
  fast repeat strokes and simple pulse counting gives 17 to 30 depending on threshold (true 18).
- Counting by motion bursts (`tools/count_strokes.py`): h and j groups right 6 of 6 at the best
  setting; 3/4 groups wrong (4, 2, 2 instead of 3). Settings were picked on the same data, and the
  signal is for the whole basket, so overlapping keys would mix. Not reliable enough; consider a
  separate one-per-strike sensor or microphone for the count.
- Live page (`tools/live.py`, port 8000): runs on the Pi Zero 2 W at about 60 fps, about a quarter
  of one core for Python. Follows basket shift. On recorded clips key order was mostly right with
  some stray and missed strikes (3/4, the outermost bar, is weakest). Live accuracy not yet tested.
- First good live test (2026-12-14): typed "jolly million pup hill", page showed
  "jjollymilionpuphil". No wrong letters; one extra j; two double letters lost (of 3 "ll").
  Calibration waits for each movement to settle and takes the darkest bar (minimum score 4).
- Double letters: strike rule changed (dark 3 frames, re-arm below 0.5, 10-frame gap). On the
  confirmed two-round clip at 60 fps: 14 of 18 repeats (was 10), 2 stray. On the other clip the
  counts are 4 and 5 where probably 3 were typed, so extra letters are possible. Not yet live tested.
- Live test of the looser rule: "jjolyymillliionpuuphill", 5 extra and 1 lost: worse.
  Reverted to 4 frames / re-arm below 0.3. The page now logs per-bar darkness (~/trace.bin on
  the Pi) so the rule can be tuned on real typing.
- Tuned on the logged bar darkness of two runs of "jolly million pup hill". Old rule: both runs
  "jolymilionpuphil" (every ll lost, all else right). Strike = over 0.8 for 4 frames, re-arm below
  0.8, gap 10: both runs exact on replay (24 nearby settings also exact). Tuned on one phrase;
  needs a live test on different words.
- Live test on new words (2026-12-14, after recalibrating): "nippy hippo milk jolly / kill him
  upon hill" shown as "nippyhippomilkjollykkillhimuponhill" (spaces not detected). All 34 letters
  and all five double letters right, one extra k. Right-hand letters only, one typist, one session.
- Known limit: a 19 px shift of the camera after calibrating (not visible by eye) stopped all
  detection; recalibrating fixed it. Automatic realignment not built (owner: not now).
- Space bar test (clip 20261214-163007, 80 fps): 10 key events (two groups of five). Typebars do
  not move. The room seen through the gap below the cover shifts about 0.3-0.4 px per step and
  holds (still-level noise 0.018 px); 7 of 10 steps clear in the automatic count. Likely cause:
  the carriage's weight moving tilts the machine slightly. Possible carriage-position signal;
  depends on a still background and the surface. Not yet tested with letters mixed in.
- "hi " x5 while recording (15 carriage steps; clip 20261214-163802): background sideways shift is
  a clear staircase, total 3.6 px, about 0.25 px a step; automatic count 14-16 by setting. A step
  with no strike nearby marked all 5 spaces in the right places. Letter detector read 9 of 10
  ("hihihihih"), so the missed i would have looked like a sixth space. Analysed offline only,
  settings chosen on this clip.
- Space detection built into `tools/live.py` (strip of background, rows 384-431; a carriage step
  with no strike within 15 frames is a space). Replay: 10 of 10 steps in the space clip; the "hi"
  clip read "hi hi hi hi h " plus one extra space for the missed i. On the Pi: 60 fps, python about
  half of one core, nothing added in 30 s idle. Not yet tested by live typing.
- Live "jolly million pup hill" with spaces showed "jjol y miklio n pup hil": each ll was one
  unbroken dark stretch (24-25 frames) and a 4-frame flicker read as k. Strikes are now judged by
  duration (singles 11-17 frames, doubles 20-26; 8 = one letter, 20 = two). Replay: all logs right
  but one extra k; space clips exact at step 0.14. Tuned on these logs; needs a live test.
- End of session: after installing the duration rule, l, o and k bars were held dark 0.15-3 s in
  six movements and printed mostly as doubles (owner was talking to others; cause not established).
  No clean live test of this version yet. See OPEN_ITEMS.md items 1 and 2.
