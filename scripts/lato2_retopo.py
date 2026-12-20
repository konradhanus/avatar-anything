"""Standalone Windows CLI wrapper for LATO.2 AI Retopology.

Delegates to the isolated ComfyUI-LATO2 Python 3.12 + PyTorch 2.8 + spconv environment
and portable Windows runner (watertight exterior fill + edge-manifold surface rebuild +
original scale/position restoration).

Usage:
    python scripts/lato2_retopo.py --mesh_in input.glb --out_dir out/04_retopo --vert_num 4500
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

COMFY_ROOT = Path(os.environ.get("COMFYUI_DIR", str(Path(__file__).resolve().parent.parent / "third_party_runtime" / "ComfyUI")))
LATO2_NODE_DIR = COMFY_ROOT / "custom_nodes" / "ComfyUI-LATO2"
LATO2_PYTHON = LATO2_NODE_DIR / "envs" / "lato2" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
LATO2_RUNNER = LATO2_NODE_DIR / "runners" / "lato2_runner.py"
LATO2_REPO = LATO2_NODE_DIR / "vendor" / "LATO.2"
LATO2_CKPT = COMFY_ROOT / "models" / "lato2"
LATO2_DINO = LATO2_CKPT / "dinov2"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run LATO.2 AI retopology on a single mesh (Windows CLI)")
    p.add_argument("--mesh_in", required=True, help="Input mesh path (.glb/.gltf/.obj/.ply/.stl)")
    p.add_argument("--out_dir", required=True, help="Output directory for the retopologized mesh")
    p.add_argument("--vert_num", type=int, default=4500, help="Target vertex count (200-5000)")
    p.add_argument("--seed", type=int, default=42, help="Random seed")
    p.add_argument("--vflow_steps", type=int, default=24, help="Vertex flow Euler steps")
    p.add_argument("--tflow_steps", type=int, default=50, help="Topology flow Euler steps")
    p.add_argument("--cfg", type=float, default=3.0, help="CFG strength")
    p.add_argument("--azimuth", type=float, default=0.0, help="Conditioning render azimuth (0=front)")
    p.add_argument("--elevation", type=float, default=10.0, help="Conditioning render elevation")
    p.add_argument("--no_solidify", action="store_true", help="Skip exterior voxel flood-fill")
    p.add_argument("--no_surface", action="store_true", help="Keep raw LATO.2 faces without manifold rebuild")
    p.add_argument("--output_name", default=None, help="Optional output filename (default: <stem>_lato2.glb)")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    mesh_in = Path(args.mesh_in).resolve()
    if not mesh_in.is_file():
        print(f"[lato2_retopo] ERROR: Input mesh not found: {mesh_in}", file=sys.stderr)
        return 1

    for label, path in [
        ("LATO.2 Python", LATO2_PYTHON),
        ("LATO.2 runner", LATO2_RUNNER),
        ("LATO.2 repo", LATO2_REPO),
        ("LATO.2 ckpt", LATO2_CKPT),
    ]:
        if not path.exists():
            print(f"[lato2_retopo] ERROR: Missing {label} at {path}", file=sys.stderr)
            return 1

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_name = args.output_name or f"{mesh_in.stem}_lato2.glb"
    mesh_out = out_dir / out_name

    vert_num = max(200, min(5000, int(args.vert_num)))

    env = os.environ.copy()
    _cache = Path(__file__).resolve().parent.parent / "cache"
    env.setdefault("HF_HOME", str(_cache / "hf"))
    env.setdefault("HUGGINGFACE_HUB_CACHE", str(_cache / "hf" / "hub"))
    env.setdefault("TORCH_HOME", str(LATO2_DINO))
    env.setdefault("TMP", str(_cache / "tmp"))
    env.setdefault("TEMP", str(_cache / "tmp"))
    env["LATO2_DINO_HUB_DIR"] = str(LATO2_DINO)

    cmd = [
        str(LATO2_PYTHON),
        str(LATO2_RUNNER),
        "--repo", str(LATO2_REPO),
        "--ckpt", str(LATO2_CKPT),
        "--input", str(mesh_in),
        "--output", str(mesh_out),
        "--vert_num", str(vert_num),
        "--seed", str(args.seed),
        "--vflow_steps", str(args.vflow_steps),
        "--tflow_steps", str(args.tflow_steps),
        "--cfg", str(args.cfg),
        "--azimuth", str(args.azimuth),
        "--elevation", str(args.elevation),
    ]
    if args.no_solidify:
        cmd.append("--no-solidify")
    if args.no_surface:
        cmd.append("--no-surface")

    print(f"[lato2_retopo] Input : {mesh_in}")
    print(f"[lato2_retopo] Output: {mesh_out} (target verts={vert_num})")
    proc = subprocess.run(cmd, env=env)
    if proc.returncode == 0 and mesh_out.is_file():
        print(f"[lato2_retopo] SUCCESS -> {mesh_out} ({mesh_out.stat().st_size / 1024:.1f} KB)")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
