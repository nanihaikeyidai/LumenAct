# -*- coding: utf-8 -*-
"""Write HAST-SEC-compatible VRM expression binds onto a Camilla / Tripo VRM.

The mesh already carries the morph targets. This script only rewrites the
VRMC_vrm expressions chunk and keeps the binary mesh unchanged.

HAST-SEC v0.1 drives preset visemes aa/ih/ou/ee/oh, blinkLeft/blinkRight
(auto-blink), and runtime names such as mouthSmile / browUpLeft that it
also registers from morph names. Painted eyes have no look-at; blink and
mouth are morphs. blinkLeft/blinkRight both bind to eye_close because the
mesh has no independent eyelids — a left-only blink still closes both eyes.

Run from a cwd that is not the repo tools/ folder.
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

HEADER = struct.Struct("<4sIIII")

# Official VRM 1.0 presets that HAST-SEC FACE_CHANNELS actually read.
PRESET = {
    "aa": "mouth_a",
    "ih": "mouth_i",
    "ou": "mouth_u",
    "ee": "mouth_e",
    "oh": "mouth_o",
    "blink": "eye_close",
    "blinkLeft": "eye_close",
    "blinkRight": "eye_close",
    "happy": "mouth_smile_1",
}

# Remaining mesh morphs, including VRC visemes and HAST runtime aliases.
# Keys are VRM expression names; values are mesh targetNames.
CUSTOM = {
    "mouthSmile": "mouth_smile_1",
    "browUpLeft": "eyebrow_up_L",
    "browUpRight": "eyebrow_up_R",
    "blush": "sp_cheek",
    "tears": "sp_tear_default",
    "starEyes": "eye_star",
    "heartEyes": "eye_heart",
    "eye_wink_1_L": "eye_wink_1_L",
    "eye_wink_1_R": "eye_wink_1_R",
    "sp_tear_cool": "sp_tear_cool",
    "vrc.v_sil": "vrc.v_sil",
    "vrc.v_aa": "vrc.v_aa",
    "vrc.v_ou": "vrc.v_ou",
    "vrc.v_ih": "vrc.v_ih",
    "vrc.v_e": "vrc.v_e",
    "vrc.v_th": "vrc.v_th",
    "vrc.v_nn": "vrc.v_nn",
    "vrc.v_dd": "vrc.v_dd",
    "vrc.v_kk": "vrc.v_kk",
    "vrc.v_ff": "vrc.v_ff",
    "vrc.v_ch": "vrc.v_ch",
    "vrc.v_rr": "vrc.v_rr",
    "vrc.v_ss": "vrc.v_ss",
    # Raw aliases so the source morph names are also addressable.
    "mouth_a": "mouth_a",
    "mouth_i": "mouth_i",
    "mouth_u": "mouth_u",
    "mouth_e": "mouth_e",
    "mouth_o": "mouth_o",
    "mouth_smile_1": "mouth_smile_1",
    "eye_close": "eye_close",
    "eyebrow_up_L": "eyebrow_up_L",
    "eyebrow_up_R": "eyebrow_up_R",
}


def read_glb(path: Path):
    data = path.read_bytes()
    magic, version, total, size, kind = HEADER.unpack_from(data)
    if (magic, version, kind) != (b"glTF", 2, 0x4E4F534A):
        raise ValueError(f"Invalid GLB/VRM: {path}")
    return json.loads(data[20:20 + size]), data[20 + size:]


def write_glb(path: Path, gltf: dict, binary: bytes) -> None:
    encoded = json.dumps(gltf, ensure_ascii=False, separators=(",", ":")).encode()
    encoded += b" " * ((4 - len(encoded) % 4) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as file:
        file.write(HEADER.pack(b"glTF", 2, 20 + len(encoded) + len(binary), len(encoded), 0x4E4F534A))
        file.write(encoded)
        file.write(binary)


def mesh_node_and_targets(gltf: dict):
    meshes = gltf.get("meshes") or []
    if not meshes:
        raise ValueError("VRM has no meshes")
    targets = (meshes[0].get("extras") or {}).get("targetNames") or []
    if not targets:
        raise ValueError("Mesh has no morph targetNames")
    node = next(
        i
        for i, n in enumerate(gltf.get("nodes") or [])
        if n.get("mesh") == 0
    )
    return node, targets


def bind(node: int, targets: list[str], morph: str) -> dict:
    if morph not in targets:
        raise KeyError(f"mesh is missing morph {morph!r}")
    return {
        "morphTargetBinds": [
            {"node": node, "index": targets.index(morph), "weight": 1}
        ]
    }


def apply_expressions(gltf: dict) -> dict:
    vrm = (gltf.get("extensions") or {}).get("VRMC_vrm")
    if not vrm:
        raise ValueError("File has no VRMC_vrm extension")
    node, targets = mesh_node_and_targets(gltf)
    missing_preset = [m for m in PRESET.values() if m not in targets]
    missing_custom = [m for m in CUSTOM.values() if m not in targets]
    if missing_preset:
        raise KeyError(f"required morphs missing: {missing_preset}")
    preset = {name: bind(node, targets, morph) for name, morph in PRESET.items()}
    custom = {
        name: bind(node, targets, morph)
        for name, morph in CUSTOM.items()
        if morph in targets and name not in preset
    }
    skipped = [name for name, morph in CUSTOM.items() if morph not in targets]
    vrm["expressions"] = {"preset": preset, "custom": custom}
    return {
        "node": node,
        "targets": targets,
        "preset": {k: PRESET[k] for k in preset},
        "custom": {k: CUSTOM[k] for k in custom},
        "skipped": skipped,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    gltf, binary = read_glb(args.input)
    report = apply_expressions(gltf)
    write_glb(args.output, gltf, binary)
    print(json.dumps({"output": str(args.output), **{k: report[k] for k in ("node", "preset", "custom", "skipped")}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
