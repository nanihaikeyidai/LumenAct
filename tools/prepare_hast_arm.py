"""Extract two local HAST-SEC arm clips for the Tripo retarget preview."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("hast_root", type=Path)
args = parser.parse_args()
skills = args.hast_root / "models/skills"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


manifest = read(skills / "manifest.json")
sources = {row["id"]: row for i in range(4) for row in read(skills / f"sources-{i}.json")}
clips = {}
for action, key in {"raise": "right-向上抬高", "wave": "right-摆动手臂"}.items():
    entry = read(skills / next(row["file"] for row in manifest["classes"] if row["key"] == key))
    # Prefer a clean sampled trajectory with no extra pose bias.
    clip = next(clip for clip in entry["skills"] if not clip.get("bias"))
    source = sources[clip["source"]]
    data = (args.hast_root / "models/trajectories" / source["file"]).read_bytes()
    stride = len(manifest["bones"]) * 16
    if hashlib.sha256(data).hexdigest() != source["sha256"] or len(data) != source["frames"] * stride:
        raise ValueError(f"Invalid HAST-SEC trajectory: {source['id']}")
    clips[action] = {
        "source": source["id"],
        "joints": [manifest["bones"][i] for i in entry["mask"]],
        "frames": [[struct.unpack_from("<4f", data, f * stride + i * 16)
                    for i in entry["mask"]] for f in range(clip["start"], clip["end"])],
    }

output = Path(__file__).resolve().parents[1] / "preview/hast-arm.local.json"
output.write_text(json.dumps({"rate": manifest["rate"], "clips": clips}), encoding="utf-8")
print(output)
