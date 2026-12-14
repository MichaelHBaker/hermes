# Open items - Hermes

Last updated: 2026-12-14

Hermes is a vintage Hermes portable typewriter (pale green, Paillard) that keeps working
normally for the operator (paper, typing) while every keystroke is captured electronically
in sync and echoed on an iPad as an email. It is NOT a mobile robot: no drive, no wheels.

1. **blocks** Keystroke sensing method. Objectives: (a) no irreversible intervention on the
   typewriter (no cutting, drilling, permanent glue); (b) secondary: changes not noticeable to
   the operator. Options: per-typebar/key switches, hall or optical sensors, microphone, camera.
   First method to test: a camera (ArduCam 12MP Camera Module 3, on the bench in a cover piece)
   - it meets (a) but FAILS (b) because the operator can see it. Record the result of the test
   and keep the other methods as candidates. Setup and pre-power checks: `docs/POC1_camera.md`.
   2026-12-14: camera works for slow single keys (9 of 11 far-half keys identified). Next:
   re-aim so the far end of the basket (0, 3/4) is fully in view, then repeat the mapping test;
   then fix the frame rate (43 of 56 fps) and test fast typing and shift.
2. **blocks** Before unattended battery use: confirm the board's low-voltage cutoff, keep the boards
   insulated and clear of typebars. No SDA pogo pin (pin 3), so battery level cannot be read.
3. **blocks** What counts as "typing": letters and symbols, shift/shift-lock, space,
   backspace (mechanical, no erase), tab, carriage return/line feed, margin release,
   overstrike, dead keys. How is a mis-strike or overstrike shown in the email?
4. **blocks** Compute and link to the iPad: small board inside the case (Pi Zero 2 W, ESP32,
   Pi 5 as on Robbie)? Wi-Fi or Bluetooth to the iPad? Where does the email actually get sent from?
5. Email behaviour: live draft, one email per page, or send on a button/gesture? Recipient,
   subject, format (plain text vs scan-like layout), line breaks matching the paper.
6. Power: the 3.7 V LiPos on the bench (e.g. MakerHawk 1000 mAh) or USB-C? Charging inside the
   case, low-voltage cutoff, on/off switch that breaks both poles.
7. Mounting inside the case and access: wiring routes, removable plates, USB-C/SD/LED/button
   reachable with the case closed, label both ends of every wire.
8. Is any camera/microphone/voice feature wanted at all (robot 1 had them), or typing capture only?
9. Later: systemd service. (Done 2026-12-14: SD image and `ssh hermes`.) Still to do on the Pi:
   persistent journal, then updates.
