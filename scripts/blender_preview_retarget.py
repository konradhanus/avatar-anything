"""Fast Headless Blender 4.2 Stage 08 Live Character Preview Retargeter.

Reuses the exact Swing+Twist, seam-welded weight polish, grounding, and cyclic loop blending
from `scripts/blender_export_stage.py`, caching a lightweight base scene (`_preview_base.blend`)
once per rig/texture so each individual Stage 08 motion retargets to a textured animated GLB
in ~2-3 seconds!

Usage:
    blender --background --python-exit-code 1 --python scripts/blender_preview_retarget.py -- \
        --rig rigged.glb --textured_ref textured.glb --base_cache 08_anim/_preview_base.blend \
        --fbx motion.fbx --clip_name walk --out_glb 08_anim/_preview/walk.glb --height 1.80
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import bpy

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from blender_export_stage import (  # noqa: E402
    clean_clip_name,
    clear_scene,
    enforce_smooth_shading,
    import_asset,
    normalize_roots,
    polish_character_weights,
    purge_orphans,
    remove_bone_shape_helpers,
    restore_pbr_textures_if_missing,
    retarget_fbx_to_armature,
)


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser(description="Fast Stage 08 single-motion character preview retarget")
    p.add_argument("--rig", required=True, help="07_rig rigged GLB")
    p.add_argument("--textured_ref", default=None, help="06_texture textured GLB")
    p.add_argument("--base_cache", required=True, help="Path to cached base .blend")
    p.add_argument("--fbx", required=True, help="Stage 08 HY-Motion FBX file")
    p.add_argument("--clip_name", default="motion", help="Clean clip name")
    p.add_argument("--out_glb", required=True, help="Destination preview GLB")
    p.add_argument("--height", type=float, default=1.80)
    return p.parse_args(argv)


def cache_is_fresh(cache_path: Path, deps: list[Path | None]) -> bool:
    if not cache_path.is_file():
        return False
    c_mtime = cache_path.stat().st_mtime
    for d in deps:
        if d and d.is_file() and d.stat().st_mtime > c_mtime:
            return False
    return True


def build_base_cache(rig_path: Path, tex_ref: Path | None, cache_path: Path, height: float) -> None:
    t0 = time.time()
    clear_scene()
    bpy.context.scene.render.fps = 30
    import_asset(rig_path)
    remove_bone_shape_helpers()
    restore_pbr_textures_if_missing(tex_ref)
    for m in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        enforce_smooth_shading(m)
    normalize_roots(height)

    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if meshes and arms:
        polish_character_weights(meshes[0], arms[0])

    purge_orphans()
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(cache_path))
    print(f"[preview_retarget] Built base cache -> {cache_path.name} in {time.time() - t0:.2f}s", flush=True)


def main() -> None:
    args = parse_args()
    t0 = time.time()
    rig_path = Path(args.rig).resolve()
    tex_ref = Path(args.textured_ref).resolve() if args.textured_ref else None
    cache_path = Path(args.base_cache).resolve()
    fbx_path = Path(args.fbx).resolve()
    out_glb = Path(args.out_glb).resolve()
    out_glb.parent.mkdir(parents=True, exist_ok=True)

    if cache_is_fresh(cache_path, [rig_path, tex_ref]):
        bpy.ops.wm.open_mainfile(filepath=str(cache_path))
    else:
        build_base_cache(rig_path, tex_ref, cache_path, args.height)

    bpy.context.scene.render.fps = 30
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not arms:
        raise RuntimeError("No Armature found in base preview rig")

    main_arm = arms[0]
    main_mesh = meshes[0] if meshes else None
    clip = clean_clip_name(args.clip_name, fbx_path.stem)

    act = retarget_fbx_to_armature(main_arm, main_mesh, fbx_path, clip, do_loop_blend=True)
    if act is None:
        raise RuntimeError(f"Failed to retarget {fbx_path.name}")

    if not main_arm.animation_data:
        main_arm.animation_data_create()
    main_arm.animation_data.action = act
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = max(2, int(round(act.frame_range[1])))
    bpy.context.scene.frame_set(1)

    for a in list(bpy.data.actions):
        if a != act:
            a.use_fake_user = False
            bpy.data.actions.remove(a)
    purge_orphans()

    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format="GLB",
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_skins=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_anim_slide_to_zero=True,
    )
    print(
        f"[preview_retarget] Exported '{clip}' -> {out_glb.name} ({out_glb.stat().st_size / 1024:.1f} KB) in {time.time() - t0:.2f}s",
        flush=True,
    )


if __name__ == "__main__":
    main()
