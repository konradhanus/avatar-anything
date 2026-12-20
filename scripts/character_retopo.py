"""Face-Priority Watertight Character Retopology CLI (CuMesh GPU + Blender 4.2).

Replaces destructive low-poly prop remeshers on detailed humanoid characters:
  1. Uses NVIDIA CUDA CuMesh (when available & mesh > 1.2M faces) to clean floaters/degenerate
     faces and simplify multi-million-tri sculpts (e.g. Direct3D-V3 11M tris) to a crisp 1.2M
     reference mesh in ~4 seconds.
  2. Runs headless Blender 4.2 (`scripts/blender_face_retopo.py`) to build a 100% watertight,
     edge-manifold, smooth-shaded mesh with dedicated polygon budget on the front face
     (eyelids, nostrils, lips, smile dimples) and shrinkwrap accuracy back to the high-poly sculpt.

Usage:
    python scripts/character_retopo.py --mesh_in refined.glb --out_dir runs/char/05b_retopo --vert_num 10000
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BLENDER_EXE = Path(os.environ.get("BLENDER_EXECUTABLE") or shutil.which("blender") or r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe")
WORKER_SCRIPT = Path(__file__).resolve().parent / "blender_face_retopo.py"
MAX_REF_FACES = 1_200_000


def progress(pct: int, msg: str) -> None:
    print(f"[retopo progress] {pct} {msg}", flush=True)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Face-Priority Watertight Character Retopology")
    p.add_argument("--mesh_in", required=True, help="High-poly input mesh (.glb/.gltf/.obj/.ply)")
    p.add_argument("--out_dir", required=True, help="Output directory")
    p.add_argument("--vert_num", type=int, default=10000, help="Target vertex count (500-50000)")
    p.add_argument("--rel_voxel", type=float, default=0.0014, help="Watertight voxel size relative to height")
    p.add_argument("--no_face_protect", action="store_true", help="Disable front-face priority weighting")
    p.add_argument("--output_name", default=None, help="Output GLB filename (default: <stem>_retopo.glb)")
    return p.parse_args()


def prepare_gpu_reference(mesh_in: Path, tmp_dir: Path) -> Path:
    """Use CuMesh CUDA GPU to clean floaters and reduce >1.2M-tri sculpts to a crisp 1.2M reference in ~4s."""
    try:
        import cumesh
        import numpy as np
        import torch
        import trimesh
    except Exception as e:
        print(f"[character_retopo] CuMesh GPU prep skipped ({e}); loading directly in Blender", flush=True)
        return mesh_in

    if not torch.cuda.is_available():
        return mesh_in

    t0 = time.time()
    progress(5, "Loading high-poly sculpt for GPU prep")
    loaded = trimesh.load(str(mesh_in), force="scene", process=False)
    meshes = [g for g in loaded.dump() if isinstance(g, trimesh.Trimesh) and len(g.faces)]
    if not meshes:
        return mesh_in
    m = trimesh.util.concatenate(meshes) if len(meshes) > 1 else meshes[0]
    n_verts, n_faces = len(m.vertices), len(m.faces)
    print(f"[character_retopo] Source mesh: {n_verts:,} verts, {n_faces:,} faces (loaded in {time.time() - t0:.2f}s)", flush=True)

    if n_faces <= MAX_REF_FACES:
        return mesh_in

    progress(10, f"GPU cleaning & reducing {n_faces // 1_000_000:.1f}M -> {MAX_REF_FACES // 1000}k reference")
    t1 = time.time()
    cm = cumesh.CuMesh()
    cm.init(
        torch.from_numpy(np.asarray(m.vertices, dtype=np.float32)).cuda(),
        torch.from_numpy(np.asarray(m.faces, dtype=np.int32)).cuda(),
    )
    cm.remove_duplicate_faces()
    cm.remove_degenerate_faces()
    cm.remove_small_connected_components(1e-4)
    cm.simplify(MAX_REF_FACES, verbose=False)
    v, f = cm.read()
    ref_path = tmp_dir / "hp_ref_gpu.glb"
    trimesh.Trimesh(vertices=v.cpu().numpy(), faces=f.cpu().numpy(), process=False).export(str(ref_path))
    del cm, v, f
    torch.cuda.empty_cache()
    print(
        f"[character_retopo] GPU reference ready: {ref_path.stat().st_size / (1024 * 1024):.1f} MB in {time.time() - t1:.2f}s",
        flush=True,
    )
    return ref_path


def main() -> int:
    args = parse_args()
    mesh_in = Path(args.mesh_in).resolve()
    if not mesh_in.is_file():
        print(f"[character_retopo] ERROR: Input mesh not found: {mesh_in}", file=sys.stderr)
        return 1
    if not BLENDER_EXE.is_file():
        print(f"[character_retopo] ERROR: Blender not found at {BLENDER_EXE}", file=sys.stderr)
        return 1
    if not WORKER_SCRIPT.is_file():
        print(f"[character_retopo] ERROR: Worker script missing: {WORKER_SCRIPT}", file=sys.stderr)
        return 1

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_name = args.output_name or f"{mesh_in.stem}_retopo.glb"
    mesh_out = out_dir / out_name
    vert_num = max(500, min(50000, int(args.vert_num)))

    print(f"[character_retopo] Input : {mesh_in}", flush=True)
    print(f"[character_retopo] Output: {mesh_out} (target verts={vert_num:,}, ~{vert_num * 2:,} tris)", flush=True)

    tmp_dir = Path(tempfile.mkdtemp(prefix="char_retopo_", dir=os.environ.get("TMP") or None))
    try:
        ref_mesh = prepare_gpu_reference(mesh_in, tmp_dir)

        cmd = [
            str(BLENDER_EXE),
            "--background",
            "--python-exit-code", "1",
            "--python", str(WORKER_SCRIPT),
            "--",
            "--input", str(ref_mesh),
            "--output", str(mesh_out),
            "--target_verts", str(vert_num),
            "--rel_voxel", str(args.rel_voxel),
        ]
        if args.no_face_protect:
            cmd.append("--no-face_protect")

        proc = subprocess.run(cmd)
        if proc.returncode == 0 and mesh_out.is_file():
            print(
                f"[character_retopo] SUCCESS -> {mesh_out} ({mesh_out.stat().st_size / 1024:.1f} KB)",
                flush=True,
            )
        return proc.returncode
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
