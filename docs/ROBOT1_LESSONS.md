# Robot 1 ("Robbie") — design summary and lessons for robot 2

Written Dec 13 2026, when robot 1 was built, wired and playing a voice-controlled catch
game with children. This file is meant to be read by a fresh session (human or Claude) that
is planning robot 2 and has not seen robot 1's history. Details live in the files it points
to; this is the map and the verdicts.

## Where the details are

| What | File |
|---|---|
| Geometry, BOM, master pin table, power architecture, print failures | `hardware/phase_1/chassis_v3.scad` (comments; see its TABLE OF CONTENTS) |
| Every wire, battery to device; all 40 Pi pins | `hardware/phase_1/claude_output/Sensor_Wiring_Reference.xlsx` |
| Print profiles (named presets) | `hardware/phase_1/PrusaSlicer_config_bundle.ini` |
| Pre-slice cooling check for big-body + small-feature parts | `hardware/phase_1/claude_output/layer_regime.py` |
| Current state, open problems, measured numbers | `OPEN_ITEMS.md` |
| Safety rules, operating sequence, Pi bring-up | `CLAUDE.md` |
| Robot software | `tests/` (run via `tests/run.sh`), `service/` |

## How we work (copy this setup for robot 2)

Owner's working style
- One step at a time: numbered steps, exact commands, then wait for the result.
- Ask for meter readings or command output rather than assuming.
- Short replies: lead with the answer; keep warnings and risks.
- Never give wiring advice without checking the wiring spreadsheet and the SCAD pin table;
  flag any pin change (both need updating).
- At the end of a working session, offer an updated `OPEN_ITEMS.md`.

Files that drive every session (create the same ones in robot 2's repo)
- `CLAUDE.md` — read first: safety rules, wiring sources of truth, git rules, deploying.
- `OPEN_ITEMS.md` — read in full at the start; every first answer ends with ONE open item
  (items marked "blocks" first).

Git (owner's standing OK, Dec 5 2026)
- `git fetch origin main` first; work from the latest `main`.
- Claude commits and pushes code and docs to `main` itself. Stage files BY NAME only —
  never `git add -A` / `git add .`: the repo folder holds private documents.
- Never commit biometric data (faces, voice prints), calibration files kept on the Pi
  (`stereo_cal.json`), or local settings (`.claude/settings.local.json`).
- No branches, PRs, amends, rebases or force-pushes unless the owner asks.

Pi and deploying
- Laptop `~/.ssh/config` has `Host robot` (key login), so Claude runs `ssh robot '...'`
  itself to pull, restart, read logs (`journalctl -u robot-voice`) and grab camera frames.
- The robot program runs as a systemd service (`service/robot-voice.service`,
  `Restart=on-failure`, `KillSignal=SIGINT`), installed by `service/install.sh`, which
  also adds sudoers rules for only `systemctl poweroff` and
  `systemctl restart|start|stop robot-voice`.
- Deploy: `ssh robot 'cd ~/ai && git pull && sudo -n systemctl restart robot-voice'`,
  then check the service is active and the start-up lines in the log. BEFORE restarting,
  check the robot is not mid-game (last `[move]` line in the last 2 min is missing or
  says `chase finished`); if unsure, ask. Never restart by killing the process: a clean
  exit does not restart (Restart=on-failure) and leaves the service stopped.
- Every motor/GPIO test runs through `bash tests/run.sh tests/<test>.py` (PWM pins
  pulled down before and after, even on Ctrl-C or ssh drop). New or disturbed wiring:
  logic only first, meter checks, then motor power with the wheels off the bench.
- Make the journal persistent on a new Pi (`sudo mkdir -p /var/log/journal`).

## What robot 1 is

- **Drive:** 4× Pololu 37D 12 V 50:1 gearmotors with encoders, Studica 100 mm slim
  mecanum wheels, 6 mm D-shaft axles in goBILDA pillow blocks, 2× Cytron MDD10A (front
  motors on channel 2, rear on channel 1).
- **Compute:** Raspberry Pi 5 8 GB + AI HAT+ 2 (Hailo-10H), active cooler, GeeekPi
  screw-terminal GPIO breakout on top of the stack.
- **Senses:** 2× Camera Module 3 Wide, 150 mm stereo baseline, ~4 in off the floor,
  mounted upside down; USB mic; USB speaker (own battery + power button). 4× HC-SR04
  sonars behind 2× Adafruit 757 level shifters — wired in the design, **not connected**
  on the robot yet.
- **Power:** Zeee 3S 5200 mAh LiPo → 25 A fuse → rocker (positive only) → XT60 bus →
  both MDD10As and a Pololu D24V50F5 5 V/5 A buck → Pi through GPIO pins 2/4 (return on
  6 and 34).
- **Structure:** PETG prints on a Prusa CORE One. Two deck skins (bottom 90 mm, top 154 mm
  up) on three front-to-back box beams (left side box, battery box, right side box);
  178 mm corner legs; camera bar on the leg posts. Parts clip or press-fit; M3 heat-set
  inserts in the box rails.
- **Software:** Python on the Pi, all offline: Hailo YOLOv8m person detection
  (letterboxed input), OpenCV YuNet faces, Vosk small-en speech with per-mode grammars,
  espeak-ng voice, stereo ranging calibrated against tape (not datasheet focal length).
  A systemd service (`robot-voice`) starts the voice program at boot.

## Keep for robot 2 (worked)

- **Mecanum + encoders + per-wheel balance.** Balancing each wheel against the four-wheel
  mean held a straight line to ~0.5 in over 1 m. Left/right balance alone still crabbed.
- **Encoders at 3.3 V straight to the Pi**, left-side mirror done in software
  (forward_dir, A/B swap) — never by swapping wires.
- **Stereo pair for range** — good to ~1 % after a three-point taped calibration.
- **Hailo for person detection**, CPU for faces and speech. Everything offline.
- **`tests/run.sh` wrapper** that pulls the PWM pins down before and after every run
  (gpiozero leaves them floating on exit).
- **Voice + a few fixed grammars** beats free speech for kids: small vocabularies per mode,
  slow speech (100 wpm, 120 ms between words) for instructions.
- **Stressed-skin box-girder chassis**: stiff, and the decks are final after one reprint.
- **Screw / lever / solder connections only** (owner rule) — no DuPont for new work.

## Change for robot 2 (hurt)

Electrical
- **GPIO breakout can be fitted rotated 180°**, which shorts buck 5 V onto pin 39/37.
  Suspected cause of a dead Pi 5. Use a keyed 40-pin IDC ribbon or a keyed connector.
- **The breakout has no retention** and no current rating; it sits on friction above a
  tall stack. One unit had an open trace (beep-test every adapter on all pins first).
- **No low-voltage cutoff.** A pack was over-discharged to 0.76 V/cell and destroyed; the
  Pi stack draws ~1 A from the pack whenever it is on. Fit a cutoff or alarm, and/or read
  pack voltage through a divider in software.
- **The rocker breaks positive only.** Real isolation means unplugging the battery. A
  double-pole switch (or a removable link that breaks both) would be better.
- **5 V rail at its limit.** Worst-case budget ≈ 5.1 A on a 5 A buck; under-voltage flags
  (`throttled=0x50000`) seen on battery boots. Size the 5 V supply with margin
  (e.g. 8–10 A) and use short, heavy 5 V/GND runs.
- **PWM inputs float with no Pi driving them** (breakout off, Pi crashed). Hardware
  pull-downs at the driver inputs were declined for robot 1; put them on robot 2's board.
- **USB speaker with its own battery and a power button** cannot be woken from software.
  Use a plain USB-powered speaker or an I2S amp.
- **Mic clips** (peak 32767 with AGC at max). Choose a mic with gain control or an I2S mic.
- Label both ends of every wire; pluggable screw terminals at every deck crossing;
  service loops.

Mechanical / access
- SD card, power button, status LED and USB-C must be reachable with the robot assembled.
- Electronics on removable plates; secure the decks before wiring.
- **Cameras at ~4 in see shins, not faces**; a standing adult's face is out of frame until
  ~90 in. If robot 2 should see faces, mount cameras higher or tilt them up.
- One camera ended up pitched ~4° — give the camera mount a way to adjust or verify pitch.
- The speaker in front of a lens blurred into the image; keep everything out of the
  cameras' field of view.

Behaviour / sensing
- **Mecanum wheels slip when turning on carpet** — turn in short pulses and check with the
  camera that the view actually turned; detect "stuck" by comparing wheel travel with the
  camera.
- **Camera-only obstacle detection was too jumpy** (stopped for far or imaginary things) and
  was removed. Robot 2 needs real range sensors (sonar, ToF, bumper) from day one; robot 1
  hit a mirror.
- **Never time things with the wall clock** on the Pi: it boots with the wrong time and
  jumps when Wi-Fi syncs it. Use a monotonic clock.
- **Make the journal persistent** on day one (`/var/log/journal`), or every crash before a
  reboot loses its log.

## Printing facts (Prusa CORE One, Prusament PETG)

- Nozzle 0.4 mm since Aug 2026. Before that a 0.6 mm nozzle was fitted while the profile
  said 0.4: every press/slip fit measured before Aug 2026 is invalid.
- Smooth PEI sheet only (textured failed with PETG). 255 °C / bed 85 °C.
- 5 mm brim on every print: add 10 mm to both footprint dimensions when checking a part
  against the 250 × 220 bed, and keep parts ≥ 10 mm apart.
- Decks: use the named preset pair `0.15mm STRUCTURAL @COREONE 0.4 - Prusa Petg deck`
  (print) + `Prusament PETG @COREONE HF0.4 - Prusa Petg deck` (filament) +
  `Prusa CORE One HF0.4 nozzle - prusa petg deck` (printer). The 0.20 mm "prusa tech petg
  deck" preset sheds every small clip off a big part (fast top infill + high fan on the
  only layers that reach max fan). Full story: CLIP ROOT ADHESION FAILURE in
  `chassis_v3.scad`. Run `layer_regime.py` on any part that mixes a large body with small
  features.
- Long rails: 18 perimeters, 0 % infill, 0.15 mm. Struts/pillars: 100 % concentric.
- Scarf seam (aligned seams built blobs → layer shift).

## Numbers worth carrying over

- Encoders: 800 A-rising edges per wheel turn (3200 full quadrature).
- One wheel turn takes ~0.7 s at 45 % duty; chase speeds 0.22–0.55 duty.
- Pi stack: ~0.8–1.1 A from the 3S pack, ~4 h of Pi time per charge budgeted.
- 5 V rail: 4.82–4.84 V idle on battery, 4.73 V with both cameras + Hailo.
- Stereo: F_PX 722 (datasheet 546 was wrong), baseline 150 mm.
- Hailo person score threshold 0.5 with letterboxed input (squashed input scored 0.35–0.83).
