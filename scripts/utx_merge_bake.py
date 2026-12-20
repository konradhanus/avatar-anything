"""Fast Dual-GPU UltraTex 2K PBR Merge Baker.

Combines the Albedo view bundle (generated on GPU 0) and the Metallic/Roughness
view bundle (generated in parallel on GPU 1) onto the shared unwrapped UV mesh
using UltraTex's native UTXFastSurfaceTextureBaker core, producing a bit-identical
2K PBR GLB in ~6-8 seconds.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

COMFY_DIR = Path(os.environ.get("COMFYUI_DIR", str(Path(__file__).resolve().parent.parent / "third_party_runtime" / "ComfyUI")))
CUSTOM_NODES_DIR = COMFY_DIR / "custom_nodes"
if str(COMFY_DIR) not in sys.path:
    sys.path.insert(0, str(COMFY_DIR))
if str(CUSTOM_NODES_DIR) not in sys.path:
    sys.path.insert(0, str(CUSTOM_NODES_DIR))


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge Dual-GPU UltraTex Albedo + MR bundles into 2K PBR GLB")
    parser.add_argument("--uv_mesh", required=True, help="Unwrapped UV mesh (.glb)")
    parser.add_argument("--albedo_manifest", required=True, help="Path to Albedo views.utx.json")
    parser.add_argument("--mr_manifest", required=True, help="Path to MR views.utx.json")
    parser.add_argument("--out_glb", required=True, help="Destination PBR textured .glb")
    parser.add_argument("--texture_size", type=int, default=2048)
    args = parser.parse_args()

    t0 = time.perf_counter()
    import numpy as np
    import torch

    from comfyui_ultratex_modular.core.contracts import MapInfo, RuntimePolicy
    from comfyui_ultratex_modular.core.fastbake import bake_surface_maps
    from comfyui_ultratex_modular.core.geometry import prepare_geometry
    from comfyui_ultratex_modular.core.materials import apply_materials, create_file
    from comfyui_ultratex_modular.core.storage import load_views
    from comfyui_ultratex_modular.mesh_loader_v2 import LoadMeshV2

    uv_mesh_path = Path(args.uv_mesh).resolve()
    albedo_manifest = Path(args.albedo_manifest).resolve()
    mr_manifest = Path(args.mr_manifest).resolve()
    out_glb = Path(args.out_glb).resolve()
    out_glb.parent.mkdir(parents=True, exist_ok=True)

    print(f"[utx_merge_bake] Loading UV mesh: {uv_mesh_path.name}", flush=True)
    load_out = LoadMeshV2.execute("(enter a custom path)", str(uv_mesh_path), True)
    mesh = load_out.args[0] if hasattr(load_out, "args") else load_out[0]

    spill_dir = str((COMFY_DIR / "output" / ".ultratex_cache").resolve())
    policy = RuntimePolicy(spill_directory=spill_dir)
    context, _ = prepare_geometry(mesh, uv_convention="v_down", policy=policy, normal_mode="smooth")
    setup = SimpleNamespace(context=context, runtime=policy)

    print(f"[utx_merge_bake] Loading Albedo + MR view bundles...", flush=True)
    albedo_views = load_views(str(albedo_manifest))
    mr_views = load_views(str(mr_manifest))

    size = int(args.texture_size)
    print(f"[utx_merge_bake] Baking {size}px PBR Surface Maps (Albedo + Metallic/Roughness)...", flush=True)
    maps, _coverage, report = bake_surface_maps(
        setup,
        albedo_views,
        size,
        completion=True,
        mr_setup=setup,
        mr_views=mr_views,
        device_preference="auto",
        detail=True,
    )

    infos = {
        name: MapInfo(context.atlas_id, name, size, size, provenance="utx-dual-gpu-fast-bake")
        for name in maps
    }
    tensors = {
        name: torch.from_numpy(np.array(value, np.float32)[None])
        for name, value in maps.items()
    }
    baked_mesh, _ = apply_materials(
        context.mesh,
        uv_convention=getattr(context, "uv_convention", "v_down"),
        map_infos=infos,
        **tensors,
    )
    glb_obj = create_file(baked_mesh)

    raw_bytes = None
    if hasattr(glb_obj, "save_to"):
        glb_obj.save_to(str(out_glb))
    else:
        data_attr = getattr(glb_obj, "data", None)
        if hasattr(data_attr, "getvalue"):
            raw_bytes = data_attr.getvalue()
        elif isinstance(data_attr, (bytes, bytearray)):
            raw_bytes = bytes(data_attr)
        elif hasattr(glb_obj, "get_stream"):
            raw_bytes = glb_obj.get_stream().read()
        if raw_bytes is None:
            raise RuntimeError(f"Unsupported File3D object returned by create_file: {type(glb_obj)}")
        out_glb.write_bytes(raw_bytes)

    dt = time.perf_counter() - t0
    kb = out_glb.stat().st_size / 1024.0
    print(
        f"[utx_merge_bake] SUCCESS -> {out_glb} ({kb:.1f} KB) in {dt:.2f}s "
        f"(device={report.get('device')}, maps={sorted(maps.keys())})",
        flush=True,
    )


if __name__ == "__main__":
    main()
