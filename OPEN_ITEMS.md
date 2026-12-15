# Open items - Hermes

Last updated: 2026-12-14 (end of first session)

Hermes is a vintage Hermes 3000 portable typewriter (pale green, Paillard) that keeps working
normally for the operator (paper, typing) while every keystroke is captured electronically
in sync and echoed on an iPad as an email. It is NOT a mobile robot.

## Where it stands
Camera method (proof of concept 1) works live on the Pi for the 11 right-hand letters
`y u i o p h j k l n m`, with spaces. Run `tools/live.py`; details in `docs/POC1_camera.md`.
Best measured, without spaces: 34 of 34 letters right plus one extra. The last changes (strike
judged by duration, spaces) are only verified by replaying logs, not by a clean live test.

## Next session, in order
1. **blocks** Clean live test of the current `tools/live.py`: calibrate, check the box stays empty
   for 30 s, then type new words with spaces and compare.
2. **blocks** Unexplained at end of session: six movements (l three times, o once, k twice) held
   bars dark 0.15 to 3 s, five of them 0.5 s or longer, and printed as doubles. The owner was
   talking to others at the time; what moved the bars is not established. Find out, and cap a long
   hold at one letter (singles measured 11-17 frames, doubles 20-26, these holds 29-191).

## Open
3. **blocks** Robustness of the camera method: a 19 px shift after calibrating stops everything
   (museum wax sag or a bump). Choose: firmer reversible mount, or software realignment
   (owner: not now). Light level also changed results during the day.
4. **blocks** Coverage: left half needs the second camera (the Pi Zero has one camera port);
   shift (seen by the camera, not built into the live page), numbers, punctuation, backspace,
   tab, carriage return (lines run together now), margin release, overstrike.
5. **blocks** Before unattended battery use: confirm the board's low-voltage cutoff, keep the boards
   insulated and clear of typebars. No SDA pogo pin (pin 3), so battery level cannot be read.
6. Spaces depend on a still room behind the typewriter and on the table (carriage steps tilt the
   machine a hair). Test other surfaces; a carriage or space-bar sensor or a microphone are the
   fallbacks.
7. Visibility: the camera method fails "operator can't see it". Hall/optical sensors and a
   microphone remain candidates.
8. Link to the iPad and email: where the email is sent from; live draft, per page or on a
   gesture; recipient, subject, format, line breaks.
9. Power and mounting inside the case: switch that breaks both poles, USB-C/SD/LED reachable,
   label both ends of any wire.
10. Is any camera/microphone/voice feature wanted beyond typing capture?
11. Later: systemd service for the live page; Pi updates.
