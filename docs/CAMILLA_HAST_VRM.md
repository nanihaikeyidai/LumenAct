# Camilla / Tripo VRM for HAST-SEC v0.1

These files are a non-commercial research trial avatar, not a product integration.

- `assets/character/tripo/lumen-tripo-hast-preview.vrm` — preferred import. Same mesh as the mouth-strengthened `lumen-tripo-face-refined.glb`, plus VRMC_vrm humanoid mapping and expression binds.
- `assets/character/tripo/lumen-tripo-hast-body.vrm` — same mesh and humanoid; expressions are kept in sync by `tools/prepare_hast_expressions.py`.

Rebuild expressions (run from a cwd other than `tools/`):

```
python tools/prepare_hast_expressions.py assets/character/tripo/lumen-tripo-hast-preview.vrm <out.vrm>
```

The original wrapper is `tools/prepare_hast_avatar.py`.

## Humanoid notes

Eye and finger bones are unweighted `HAST_anchor_*` nodes. They satisfy the HAST-SEC importer but do not deform Tripo’s painted eyes or fused fingers. Look-at will not move the painted irises.

## Expression mapping (HAST-SEC names)

HAST-SEC v0.1 reads VRM presets `aa`, `ih`, `ou`, `ee`, `oh`, `blinkLeft`, `blinkRight`, and expands `happy` / `angry` / `sad` / `relaxed` into finer channels such as `mouthSmile` and `browUpLeft`. Auto-blink writes `blinkLeft` and `blinkRight`.

| VRM expression | Mesh morph | Notes |
|---|---|---|
| aa | mouth_a | viseme |
| ih | mouth_i | viseme |
| ou | mouth_u | viseme |
| ee | mouth_e | viseme |
| oh | mouth_o | viseme |
| blink, blinkLeft, blinkRight | eye_close | both sides use the combined close morph; the mesh has no independent eyelids |
| happy, mouthSmile, mouth_smile_1 | mouth_smile_1 | smile |
| browUpLeft / eyebrow_up_L | eyebrow_up_L | |
| browUpRight / eyebrow_up_R | eyebrow_up_R | |
| blush | sp_cheek | |
| tears | sp_tear_default | |
| starEyes | eye_star | |
| heartEyes | eye_heart | |
| vrc.v_sil, vrc.v_aa, vrc.v_ou, vrc.v_ih, vrc.v_e, vrc.v_th, vrc.v_nn, vrc.v_dd, vrc.v_kk, vrc.v_ff, vrc.v_ch, vrc.v_rr, vrc.v_ss | same morph names | present on the mesh; bound as custom expressions |
| eye_wink_1_L, eye_wink_1_R, sp_tear_cool | same | custom extras |

Missing morphs that HAST also looks for (eyebrow_down_*, eye_surprised_*, eye_smile, mouth_angry_1, and similar) are not on this mesh and are left unbound.
