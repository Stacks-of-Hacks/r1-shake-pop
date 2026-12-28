# Shake Pop

An r1 creation for the rabbit r1 (240 × 282 portrait, one self-contained `index.html`, no network calls).

## How to play

- Tap the screen or press the side button to start.
- Shake the r1 to pop three kernels a shake and add three points.
- Clear the box for a five-point refill bonus.
- A round lasts 20 seconds. At **TIME!**, shake or tap to replay.
- Best score is saved on the device.

Shake detection uses the r1 SDK accelerometer (`window.creationSensors.accelerometer`) with a `devicemotion` fallback.

## Files

| file | what it is |
| --- | --- |
| `index.html` | the whole game |
| `install.html` | install sheet with the QR code |
| `qr.png` | QR code for the creation (encodes `qr-payload.json`) |
| `qr-payload.json` | the r1 creations payload |
| `icon.png` | creation icon (256 × 256) |
| `make_qr.py`, `make_icon.py` | regenerate `qr.png` / `icon.png` (python3, no dependencies) |

## Live address

https://stacks-of-hacks.github.io/r1-shake-pop/

## Publishing (GitHub Pages, repo `Stacks-of-Hacks/r1-shake-pop`)

Using a classic personal access token with the `repo` scope, through the REST API:

1. `POST /user/repos` — `{"name":"r1-shake-pop","public":true}` (skip if it exists).
2. `PUT /repos/Stacks-of-Hacks/r1-shake-pop/contents/<path>` for each file (`{"message":"...","content":<base64>,"branch":"main"}`); the first creates `main`.
3. `POST /repos/Stacks-of-Hacks/r1-shake-pop/pages` — `{"source":{"branch":"main","path":"/"}}`.
4. Wait for the Pages build, then open https://stacks-of-hacks.github.io/r1-shake-pop/.

## Adding it to the r1

1. Open the **creations** card.
2. Tap **add via QR code**.
3. Scan `qr.png` (or the QR on `install.html`).
4. Open **shake pop** at the bottom of the card stack.
