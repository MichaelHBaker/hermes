# CLAUDE.md - Hermes (robot 2)

Hermes = a vintage Hermes typewriter whose typing is captured and echoed to an iPad as an
email. The operator uses the typewriter normally. Never modify the typewriter irreversibly
(no cutting/drilling/permanent glue) without asking.
Objectives: (1) no irreversible interventions; (2) secondary: nothing the operator can see or feel.

Read this first, every session.

## Before anything else
1. `git fetch origin main`; work from the latest `main`.
2. Read `OPEN_ITEMS.md` in full.
3. End every first answer with ONE open item (items marked "blocks" first).
4. At the end of a working session, offer an updated `OPEN_ITEMS.md`.

## Owner's working style
- One step at a time: numbered steps, exact commands, then wait for the result.
- Ask for meter readings or command output rather than assuming.
- Short replies: lead with the answer; keep warnings and risks.
- Never give wiring advice without checking the wiring spreadsheet and the pin table
  (both TBD for Hermes); flag any pin change (both need updating).

## Git
- Standing OK (owner, 2026-12-14): Claude commits and pushes code and docs to `main` itself.
- Stage files BY NAME only, never `git add -A` / `git add .` (the repo is public and the
  folder may hold private documents).
- Never commit biometric data (faces, voice prints), calibration files kept on the robot
  (e.g. `stereo_cal.json`), keys, or `.claude/settings.local.json`.
- No branches, PRs, amends, rebases or force-pushes unless the owner asks.

## Safety and design rules carried over from robot 1 (see docs/ROBOT1_LESSONS.md)
Only the electrical, wiring, software and workflow rules apply; drive, mecanum, stereo and
printing notes are mostly irrelevant.
- Keyed connector for the Pi GPIO (no rotatable breakout); no DuPont for new work: screw,
  lever or solder connections only.
- Low-voltage cutoff or alarm, plus pack voltage readable in software.
- Double-pole isolation (or a removable link that breaks both poles).
- 5 V supply sized with margin (8-10 A), short heavy 5 V/GND runs.
- Hardware pull-downs on motor-driver PWM inputs.
- Real range sensors (sonar, ToF, bumper) from day one.
- Every motor/GPIO test runs through a wrapper that pulls PWM pins down before and after.
- Encoders at 3.3 V straight to the Pi; mirror in software, never by swapping wires.
- Monotonic clock only; persistent journal on a new Pi (`/var/log/journal`).
- Label both ends of every wire; SD card, power button, LED and USB-C reachable assembled.
- New or disturbed wiring: logic only first, meter checks, then motor power with wheels off.

## Sources of truth (all TBD)
- Wiring spreadsheet: TBD
- Pin table / CAD: TBD
- Pi: Zero 2 W, Raspberry Pi OS Lite 64-bit (trixie), host `hermes`; laptop `~/.ssh/config` has
  `Host hermes` (key login, user `michael`). sudo needs a password: the owner runs sudo commands.
- Wi-Fi: iPhone hotspot with "Maximize Compatibility" ON (the Zero 2 W is 2.4 GHz only).
- Deploy service: TBD. For now `scp tools/live.py hermes:live.py` and run it with nohup;
  see "How to run" in `docs/POC1_camera.md`.
