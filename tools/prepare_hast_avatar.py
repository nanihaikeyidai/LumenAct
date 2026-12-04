"""Build a HAST-SEC body compatibility VRM from the refined Tripo GLB.

Eye and finger nodes are unweighted compatibility anchors. They do not move
Tripo's painted eyes or fused fingers, and do not replace a deforming hand rig.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import struct

HEADER = struct.Struct("<4sIIII")


def read_glb(path):
    data = path.read_bytes()
    magic, version, total, size, kind = HEADER.unpack_from(data)
    if (magic, version, total, kind) != (b"glTF", 2, len(data), 0x4E4F534A):
        raise ValueError(f"Invalid GLB: {path}")
    return json.loads(data[20:20 + size]), data[20 + size:]


def build(base, original, sample):
    nodes = base["nodes"]
    names = {node["name"]: i for i, node in enumerate(nodes) if "name" in node}
    vrm = deepcopy(original["extensions"]["VRMC_vrm"])
    vrm.pop("lookAt", None)
    vrm.pop("firstPerson", None)
    vrm["meta"].pop("thumbnailImage", None)
    bones = vrm["humanoid"]["humanBones"]
    for bone in bones.values():
        bone["node"] = names[original["nodes"][bone["node"]]["name"]]
    mesh_index, mesh_node = next((node["mesh"], i) for i, node in enumerate(nodes)
                                 if "mesh" in node and "skin" in node)
    targets = base["meshes"][mesh_index]["extras"]["targetNames"]
    presets = {
        "aa": "mouth_a", "ih": "mouth_i", "ou": "mouth_u", "ee": "mouth_e",
        "oh": "mouth_o", "blink": "eye_close", "blinkLeft": "eye_close",
        "blinkRight": "eye_close", "happy": "mouth_smile_1",
    }
    # After a rebuild, run tools/prepare_hast_expressions.py to refresh the full custom viseme table.
    vrm["expressions"] = {"preset": {
        name: {"morphTargetBinds": [{"node": mesh_node, "index": targets.index(target), "weight": 1}]}
        for name, target in presets.items() if target in targets
    }}

    reference = sample["extensions"]["VRMC_vrm"]["humanoid"]["humanBones"]
    reference_nodes = sample["nodes"]
    missing = {}
    for name, bone in reference.items():
        if name.endswith("Eye"):
            missing[name] = "head"
        elif any(part in name for part in ("Thumb", "Index", "Middle", "Ring", "Little")):
            index = bone["node"]
            parents = {child: parent for parent, node in enumerate(reference_nodes)
                       for child in node.get("children", [])}
            parent = parents[index]
            reference_names = {b["node"]: n for n, b in reference.items()}
            missing[name] = reference_names[parent]

    def add_anchor(name):
        if name in bones:
            return bones[name]["node"]
        parent_name = missing[name]
        parent_index = add_anchor(parent_name)
        ref = reference_nodes[reference[name]["node"]]
        node = {"name": f"HAST_anchor_{name}"}
        # The original armature uses a scaled scene root. Keep small,
        # nonzero offsets to allow the runtime's joint-axis calculations.
        node["translation"] = [round(float(v) * 100, 5) for v in ref.get("translation", [0, .01, 0])]
        if "rotation" in ref:
            node["rotation"] = ref["rotation"]
        index = len(nodes)
        nodes.append(node)
        nodes[parent_index].setdefault("children", []).append(index)
        bones[name] = {"node": index}
        return index

    for name in missing:
        add_anchor(name)
    base.setdefault("extensions", {})["VRMC_vrm"] = vrm
    base.setdefault("extensionsUsed", []).append("VRMC_vrm")
    base.setdefault("extras", {})["hastCompatibility"] = "Unweighted eye and finger anchors"
    return len(missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refined", type=Path)
    parser.add_argument("original", type=Path)
    parser.add_argument("sample", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    gltf, binary = read_glb(args.refined)
    original, _ = read_glb(args.original)
    sample, _ = read_glb(args.sample)
    added = build(gltf, original, sample)
    encoded = json.dumps(gltf, ensure_ascii=False, separators=(",", ":")).encode()
    encoded += b" " * (-len(encoded) % 4)
    with args.output.open("xb") as file:
        file.write(HEADER.pack(b"glTF", 2, 20 + len(encoded) + len(binary), len(encoded), 0x4E4F534A))
        file.write(encoded)
        file.write(binary)
    print(f"Created {args.output} with {added} unweighted compatibility anchors")


if __name__ == "__main__":
    main()
