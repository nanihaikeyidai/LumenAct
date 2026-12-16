# Camilla – 2D jointed animation clips

These clips are **piece-based 2D jointed (cut-out) animation**: the approved Camilla still was cut into body, upper-arm, forearm and hand pieces, and each frame is rendered by rotating/scaling those pieces around shoulder, elbow and wrist pivots, plus eye blinks, mouth shapes and a breathing/sway transform.
They are **not a Live2D Cubism model** (no .moc3 / .model3.json); they are pre-rendered video loops.

All clips: 1024×1024, 30 fps, no text, no props (no pointer, no book), one pair of arms at all times, poses change by continuous joint motion (no cross-fades).

| Clip | Transparent (overlay) | Preview (checkerboard) | Duration | Frames | Loop point |
|---|---|---|---|---|---|
| idle_cycle | `camilla_idle_cycle_transparent.webm` | `camilla_idle_cycle_checkerboard.mp4` | 16.0 s | 480 | frame 479 → frame 0 (default pose → hands-on-hips → arms crossed → default) |
| wave | `camilla_wave_transparent.webm` | `camilla_wave_checkerboard.mp4` | 5.0 s | 150 | frame 149 → frame 0 (starts/ends in default pose) |
| think | `camilla_think_transparent.webm` | `camilla_think_checkerboard.mp4` | 6.0 s | 180 | frame 179 → frame 0 (starts/ends in default pose) |
| explain | `camilla_explain_transparent.webm` | `camilla_explain_checkerboard.mp4` | 6.0 s | 180 | frame 179 → frame 0 (starts/ends in default pose) |
| shrug | `camilla_shrug_transparent.webm` | `camilla_shrug_checkerboard.mp4` | 5.0 s | 150 | frame 149 → frame 0 (starts/ends in default pose) |

Each clip loops seamlessly on its own (breathing and sway periods divide the clip length), and since every clip starts and ends in the same default pose, clips can be chained back-to-back (e.g. idle_cycle → wave → idle_cycle).

## Motions
- **idle_cycle** – corrected v2 main loop: default → hands on hips (2.4–3.8 s) → arms crossed (7.0–8.5 s) → default (11.6–13.1 s), with talking mouth and blinks.
- **wave** – right arm (screen right) rises (0.3–1.3 s), waves (1.3–3.5 s), lowers (3.5–4.6 s).
- **think** – one hand rises to the chin, the other forearm crosses to support the elbow (0.3–1.5 s); holds with small finger taps (1.5–4.5 s); returns (4.5–5.7 s).
- **explain** – empty open palm presented toward screen left (0.3–1.4 s), beat gestures while talking (1.4–4.6 s), returns (4.6–5.7 s). Nothing is held in the hand.
- **shrug** – tsundere palms-out shrug with shoulder lift and half-lidded eyes (0.3–1.3 s in, hold to 3.5 s, back by 4.6 s).

## Usage
Use the **VP9 WebM** files for live overlays (alpha channel, `alpha_mode=1`; decode with libvpx-vp9 / a browser `<video>` element to get transparency). The MP4 files are checkerboard previews only and have no alpha.
