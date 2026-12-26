#!/usr/bin/env python3
# License: GPL-3.0
"""Export every size in SIZES and check each mesh. Needs OpenSCAD and trimesh.

    OPENSCAD=/path/to/openscad python build.py [tag_radius]
"""
from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import trimesh

HERE = Path(__file__).resolve().parent
OPENSCAD = os.environ.get("OPENSCAD", "/mnt/c/Program Files/OpenSCAD/openscad.com")
SIZES = ((50, 53), (53, 56), (56, 59), (72, 75))      # hub hole range, mm
FACE_T, RING_DEPTH, PETG_G_PER_MM3 = 1.6, 12.0, 0.00127


def scad(out: str, *defs: str) -> None:
    # Relative names from the right folder: works for a Windows OpenSCAD under WSL.
    args = [a for d in defs for a in ("-D", d)]
    r = subprocess.run([OPENSCAD, "-o", out, *args, "spool_tag_holder.scad"],
                       cwd=HERE, capture_output=True, text=True)
    if r.returncode or "WARNING" in r.stderr or "ERROR" in r.stderr:
        raise SystemExit(f"{out}: {r.stderr.strip()[-600:]}")


def build(size: tuple[int, int], tag_radius: float) -> str:
    lo, hi = size
    name = f"spool_tag_holder_hub{lo}-{hi}.stl"
    scad(name, f"bore_min={lo}", f"bore_max={hi}", f"tag_radius={tag_radius}")
    m = trimesh.load(HERE / name)
    dims = m.extents
    problems = [text for bad, text in (
        (not m.is_watertight, "not watertight"),
        (m.body_count != 1, f"{m.body_count} loose bodies"),
        (abs(m.bounds[0][2]) > 1e-3, "not sitting on the bed"),
        (abs(dims[2] - FACE_T - RING_DEPTH) > 1e-3, f"height {dims[2]:.2f}"),
        (m.bounds[1][0] > 92, "reaches the rim"),
    ) if bad]
    if problems:
        raise SystemExit(f"{name}: {', '.join(problems)}")
    m.export(HERE / name)      # OpenSCAD writes ASCII; binary is a fifth of the size
    return (f"{name}: OK, {dims[0]:.0f} x {dims[1]:.0f} x {dims[2]:.1f} mm, "
            f"{m.volume * PETG_G_PER_MM3:.1f} g solid PETG")


def main() -> None:
    radius = float(sys.argv[1]) if len(sys.argv) > 1 else 62.0
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(lambda s: build(s, radius), SIZES):
            print(line)


if __name__ == "__main__":
    main()
