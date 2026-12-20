"""Headless Blender 4.2 Stage 09: Restore 2K PBR textures, bake 2K Normal Map from High-Poly
Direct3D-V3 sculpt, polish game-ready skin weights (skirt/apron anti-clipping, hair/shoulder
cleanup, wrist smoothing, max 4 influences), retarget all 08_anim motions with full 3D
Swing+Twist hand/limb alignment, ground contact at Z=0, seamless cyclic loop blending, clean
scale=1.0, and export game-ready GLB / FBX / Blend.

Usage:
    blender --background --python-exit-code 1 --python scripts/blender_export_stage.py -- \
        --input rigged.glb --textured_ref textured.glb --highpoly_ref refined.glb \
        --anims_json anims.json --out_dir runs/char/09_export --name character --height 1.80
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.kdtree import KDTree

# Ordered strictly parent-before-child so hierarchical world-space retargeting solves cleanly in one pass.
SMPLX_TO_MIXAMO = [
    ("Pelvis", "Hips"),
    ("Spine1", "Spine"),
    ("Spine2", "Spine1"),
    ("Spine3", "Spine2"),
    ("Neck", "Neck"),
    ("Head", "Head"),
    ("L_Collar", "LeftShoulder"),
    ("L_Shoulder", "LeftArm"),
    ("L_Elbow", "LeftForeArm"),
    ("L_Wrist", "LeftHand"),
    ("R_Collar", "RightShoulder"),
    ("R_Shoulder", "RightArm"),
    ("R_Elbow", "RightForeArm"),
    ("R_Wrist", "RightHand"),
    ("L_Hip", "LeftUpLeg"),
    ("L_Knee", "LeftLeg"),
    ("L_Ankle", "LeftFoot"),
    ("L_Foot", "LeftToeBase"),
    ("R_Hip", "RightUpLeg"),
    ("R_Knee", "RightLeg"),
    ("R_Ankle", "RightFoot"),
    ("R_Foot", "RightToeBase"),
    ("L_Thumb1", "LeftHandThumb1"), ("L_Thumb2", "LeftHandThumb2"), ("L_Thumb3", "LeftHandThumb3"),
    ("L_Index1", "LeftHandIndex1"), ("L_Index2", "LeftHandIndex2"), ("L_Index3", "LeftHandIndex3"),
    ("L_Middle1", "LeftHandMiddle1"), ("L_Middle2", "LeftHandMiddle2"), ("L_Middle3", "LeftHandMiddle3"),
    ("L_Ring1", "LeftHandRing1"), ("L_Ring2", "LeftHandRing2"), ("L_Ring3", "LeftHandRing3"),
    ("L_Pinky1", "LeftHandPinky1"), ("L_Pinky2", "LeftHandPinky2"), ("L_Pinky3", "LeftHandPinky3"),
    ("R_Thumb1", "RightHandThumb1"), ("R_Thumb2", "RightHandThumb2"), ("R_Thumb3", "RightHandThumb3"),
    ("R_Index1", "RightHandIndex1"), ("R_Index2", "RightHandIndex2"), ("R_Index3", "RightHandIndex3"),
    ("R_Middle1", "RightHandMiddle1"), ("R_Middle2", "RightHandMiddle2"), ("R_Middle3", "RightHandMiddle3"),
    ("R_Ring1", "RightHandRing1"), ("R_Ring2", "RightHandRing2"), ("R_Ring3", "RightHandRing3"),
    ("R_Pinky1", "RightHandPinky1"), ("R_Pinky2", "RightHandPinky2"), ("R_Pinky3", "RightHandPinky3"),
]

# Limb direction pairs (src_child, tgt_child) used to compute exact T-pose -> A-pose swing offset.
LIMB_DIR_CHILDREN = {
    "LeftArm": ("L_Elbow", "LeftForeArm"),
    "LeftForeArm": ("L_Wrist", "LeftHand"),
    "LeftHand": ("L_Middle1", "LeftHandMiddle1"),
    "RightArm": ("R_Elbow", "RightForeArm"),
    "RightForeArm": ("R_Wrist", "RightHand"),
    "RightHand": ("R_Middle1", "RightHandMiddle1"),
    "LeftUpLeg": ("L_Knee", "LeftLeg"),
    "LeftLeg": ("L_Ankle", "LeftFoot"),
    "RightUpLeg": ("R_Knee", "RightLeg"),
    "RightLeg": ("R_Ankle", "RightFoot"),
}

LOOP_KEYWORDS = (
    "idle", "walk", "march", "run", "jog", "sprint", "work", "breathe",
    "patrol", "carry", "talk", "dance", "swim", "fly", "stand", "loop",
)
ONESHOT_KEYWORDS = ("death", "die", "fall", "collapse", "hit", "react", "attack", "strike", "slash", "jump", "dodge", "roll")


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--textured_ref", default=None, help="Optional 06_texture GLB to restore stripped PBR textures")
    p.add_argument("--highpoly_ref", default=None, help="Optional 04_direct3d_v3 high-poly sculpt to bake 2K Normal Map")
    p.add_argument("--anims_json", default=None, help="Optional JSON file with [{name, path}] motion clips")
    p.add_argument("--anims_dir", default=None, help="Optional directory containing .fbx animations")
    p.add_argument("--out_dir", required=True)
    p.add_argument("--name", default="character")
    p.add_argument("--height", type=float, default=1.80)
    p.add_argument("--normal_size", type=int, default=2048, help="Normal map resolution when baking from highpoly_ref")
    p.add_argument("--no_normal_bake", action="store_true", help="Skip high-poly Normal Map baking")
    p.add_argument("--no_weight_polish", action="store_true", help="Skip skirt/hair/wrist weight smoothing")
    p.add_argument("--no_loop_blend", action="store_true", help="Skip cyclic loop seam blending")
    return p.parse_args(argv)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def purge_orphans() -> None:
    """Purge all orphaned meshes, materials, images, armatures, and unused actions."""
    for _ in range(3):
        try:
            bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
        except Exception:
            break
    for coll in (bpy.data.images, bpy.data.materials, bpy.data.meshes, bpy.data.armatures):
        for db in list(coll):
            if db.users == 0:
                try:
                    coll.remove(db)
                except Exception:
                    pass


def import_asset(path: Path) -> None:
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported input format: {ext}")


def remove_bone_shape_helpers() -> None:
    """Remove unskinned helper meshes (like glTF-imported Icosphere bone shapes) so they never render in-game."""
    for obj in list(bpy.data.objects):
        if obj.type != "MESH":
            continue
        colls = [c.name for c in getattr(obj, "users_collection", [])]
        is_helper = (
            any("glTF_not_exported" in c for c in colls)
            or (
                obj.name.startswith("Icosphere")
                and len(obj.vertex_groups) == 0
                and len(obj.data.materials) == 0
                and len(obj.data.vertices) <= 200
            )
        )
        if is_helper:
            print(f"[blender_export] Removing stray helper mesh: {obj.name}", flush=True)
            bpy.data.objects.remove(obj, do_unlink=True)


def enforce_smooth_shading(mesh_obj: bpy.types.Object) -> None:
    """Clear faceted custom split normals and force smooth vertex normals across organic character surfaces."""
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    try:
        bpy.ops.mesh.custom_splitnormals_clear()
    except Exception:
        pass
    n_polys = len(mesh_obj.data.polygons)
    if n_polys > 0:
        mesh_obj.data.polygons.foreach_set("use_smooth", np.ones(n_polys, dtype=bool))
        mesh_obj.data.update()


def restore_pbr_textures_if_missing(textured_ref: Path | None) -> None:
    """If SkinTokens 07_rig stripped embedded PBR textures (or scrambled UVs),
    import the pristine 06_texture mesh (intact 2K UVs + PBR material) and transfer
    the 65 SkinTokens bone vertex weights onto it via nearest-vertex Data Transfer.
    """
    if not textured_ref or not textured_ref.is_file():
        return
    if len(bpy.data.images) > 0:
        return

    rig_meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if not rig_meshes:
        return

    before_objs = set(bpy.data.objects)
    before_mats = set(bpy.data.materials)
    try:
        import_asset(textured_ref)
    except Exception as e:
        print(f"[blender_export] Warning: failed to import textured_ref {textured_ref}: {e}", flush=True)
        return

    ref_objs = [o for o in bpy.data.objects if o not in before_objs]
    ref_meshes = [o for o in ref_objs if o.type == "MESH" and len(o.data.materials) > 0]
    if not ref_meshes or len(bpy.data.images) == 0:
        for o in ref_objs:
            bpy.data.objects.remove(o, do_unlink=True)
        return

    tex_mesh = ref_meshes[0]
    rig_mesh = rig_meshes[0]

    if len(ref_meshes) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for rm in ref_meshes:
            rm.select_set(True)
        bpy.context.view_layer.objects.active = tex_mesh
        bpy.ops.object.join()

    bpy.ops.object.select_all(action="DESELECT")
    tex_mesh.select_set(True)
    bpy.context.view_layer.objects.active = tex_mesh
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    tex_mesh.vertex_groups.clear()
    for vg in rig_mesh.vertex_groups:
        tex_mesh.vertex_groups.new(name=vg.name)

    dt = tex_mesh.modifiers.new("TransferSkinWeights", "DATA_TRANSFER")
    dt.object = rig_mesh
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "NEAREST"
    bpy.ops.object.modifier_apply(modifier=dt.name)

    if armatures:
        arm = armatures[0]
        tex_mesh.parent = arm
        tex_mesh.matrix_parent_inverse = arm.matrix_world.inverted()
        arm_mod = tex_mesh.modifiers.new("Armature", "ARMATURE")
        arm_mod.object = arm
        arm_mod.use_deform_preserve_volume = True

    tex_mesh.name = rig_mesh.name
    for rm in rig_meshes:
        bpy.data.objects.remove(rm, do_unlink=True)
    for o in ref_objs:
        if o != tex_mesh and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    for m in list(before_mats):
        if m.users == 0:
            bpy.data.materials.remove(m)

    print(
        f"[blender_export] Transferred {len(tex_mesh.vertex_groups)} bone weights onto pristine textured mesh "
        f"({len(bpy.data.images)} 2K textures) from {textured_ref.name}",
        flush=True,
    )


def compute_obj_world_bounds(obj: bpy.types.Object) -> tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for c in obj.bound_box:
        w = obj.matrix_world @ Vector(c)
        lo.x, lo.y, lo.z = min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)
        hi.x, hi.y, hi.z = max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)
    return lo, hi


def bake_normal_map_from_highpoly(target_mesh: bpy.types.Object, highpoly_ref: Path | None, tex_size: int = 2048) -> None:
    """Bake a crisp tangent-space Normal Map from the 04_direct3d_v3 high-poly sculpt onto target_mesh.

    Recovers fine facial anatomy (eyelids, nostrils, lips), hair strands, corset lacing, and
    fabric folds directly onto the game-ready character's Principled BSDF.
    """
    if not highpoly_ref or not highpoly_ref.is_file():
        return
    if not target_mesh.data.uv_layers or len(target_mesh.data.materials) == 0:
        print("[blender_export] Skipping normal bake: target mesh lacks UVs or material", flush=True)
        return

    mat = target_mesh.data.materials[0]
    if not mat or not mat.use_nodes:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return
    # Do not overwrite if a normal map is already connected
    if bsdf.inputs["Normal"].is_linked:
        print("[blender_export] Material already has a Normal Map linked; skipping bake", flush=True)
        return

    t0 = time.time()
    print(f"[blender_export] Baking {tex_size}px Tangent Normal Map from high-poly sculpt: {highpoly_ref.name}...", flush=True)

    before_objs = set(bpy.data.objects)
    try:
        import_asset(highpoly_ref)
    except Exception as e:
        print(f"[blender_export] Warning: failed to import highpoly_ref {highpoly_ref}: {e}", flush=True)
        return

    hp_objs = [o for o in bpy.data.objects if o not in before_objs]
    hp_meshes = [o for o in hp_objs if o.type == "MESH"]
    if not hp_meshes:
        for o in hp_objs:
            bpy.data.objects.remove(o, do_unlink=True)
        return

    hp = hp_meshes[0]
    if len(hp_meshes) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for hm in hp_meshes:
            hm.select_set(True)
        bpy.context.view_layer.objects.active = hp
        bpy.ops.object.join()

    # Ensure smooth shading on high-poly sculpt so baked normals are silky smooth
    enforce_smooth_shading(hp)

    # Align high-poly bounding box exactly onto target_mesh (handles normalized 1.80m or raw unit space)
    t_lo, t_hi = compute_obj_world_bounds(target_mesh)
    h_lo, h_hi = compute_obj_world_bounds(hp)
    t_sz = t_hi - t_lo
    h_sz = h_hi - h_lo
    if h_sz.z > 1e-4 and t_sz.z > 1e-4:
        ratio = t_sz.z / h_sz.z
        if abs(ratio - 1.0) > 0.005:
            hp.scale = (hp.scale.x * ratio, hp.scale.y * ratio, hp.scale.z * ratio)
            bpy.context.view_layer.update()
            h_lo, h_hi = compute_obj_world_bounds(hp)
        t_c = 0.5 * (t_lo + t_hi)
        h_c = 0.5 * (h_lo + h_hi)
        delta = t_c - h_c
        if delta.length > 1e-4:
            hp.location += delta
            bpy.context.view_layer.update()

    # Temporarily disable Armature modifier on target_mesh so bake happens strictly in rest pose
    arm_mods = [m for m in target_mesh.modifiers if m.type == "ARMATURE"]
    prev_vp = [m.show_viewport for m in arm_mods]
    prev_ren = [m.show_render for m in arm_mods]
    for m in arm_mods:
        m.show_viewport = False
        m.show_render = False

    # Create target Non-Color normal image & active image node
    norm_img = bpy.data.images.new(name="Baked_Normal_2K", width=tex_size, height=tex_size, alpha=False, float_buffer=False)
    norm_img.colorspace_settings.name = "Non-Color"
    # Neutral tangent normal fill (0.5, 0.5, 1.0) so any missed ray stays flat
    neutral = np.tile(np.array([0.5, 0.5, 1.0, 1.0], dtype=np.float32), tex_size * tex_size)
    norm_img.pixels.foreach_set(neutral)

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.name = "BakedNormalTex"
    tex_node.image = norm_img
    tex_node.select = True
    nt.nodes.active = tex_node

    scene = bpy.context.scene
    prev_engine = scene.render.engine
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False

    # Prefer CUDA GPU for ~3-5s bake, safely fall back to CPU if headless CUDA unavailable
    bake_device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.get_devices()
        cuda_devs = [d for d in prefs.devices if d.type == "CUDA"]
        if cuda_devs:
            for d in prefs.devices:
                d.use = (d.type == "CUDA")
            scene.cycles.device = "GPU"
            bake_device = "CUDA"
        else:
            scene.cycles.device = "CPU"
    except Exception:
        scene.cycles.device = "CPU"

    char_h = max(float(t_sz.z), 0.1)
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = char_h * 0.022
    scene.render.bake.max_ray_distance = char_h * 0.045
    scene.render.bake.normal_space = "TANGENT"
    scene.render.bake.normal_r = "POS_X"
    scene.render.bake.normal_g = "POS_Y"
    scene.render.bake.normal_b = "POS_Z"
    scene.render.bake.margin = 12
    scene.render.bake.margin_type = "EXTEND"

    bpy.ops.object.select_all(action="DESELECT")
    hp.select_set(True)
    target_mesh.select_set(True)
    bpy.context.view_layer.objects.active = target_mesh

    baked_ok = False
    try:
        bpy.ops.object.bake(type="NORMAL")
        baked_ok = True
    except Exception as e:
        if bake_device != "CPU":
            print(f"[blender_export] CUDA normal bake fallback to CPU ({e})", flush=True)
            scene.cycles.device = "CPU"
            try:
                bpy.ops.object.bake(type="NORMAL")
                baked_ok = True
            except Exception as e2:
                print(f"[blender_export] Warning: Normal bake failed: {e2}", flush=True)
        else:
            print(f"[blender_export] Warning: Normal bake failed: {e}", flush=True)

    scene.render.engine = prev_engine
    for m, vp, rn in zip(arm_mods, prev_vp, prev_ren):
        m.show_viewport = vp
        m.show_render = rn

    if baked_ok:
        # Pack baked normal map cleanly into memory and connect to Principled BSDF
        try:
            norm_img.pack()
        except Exception:
            pass
        norm_map = nt.nodes.new("ShaderNodeNormalMap")
        norm_map.name = "BakedNormalMap"
        norm_map.space = "TANGENT"
        norm_map.inputs["Strength"].default_value = 0.85
        nt.links.new(tex_node.outputs["Color"], norm_map.inputs["Color"])
        nt.links.new(norm_map.outputs["Normal"], bsdf.inputs["Normal"])
        print(f"[blender_export] Baked {tex_size}px Tangent Normal Map ({bake_device}) in {time.time() - t0:.1f}s", flush=True)
    else:
        nt.nodes.remove(tex_node)
        bpy.data.images.remove(norm_img)

    # Remove temporary high-poly objects immediately
    for o in hp_objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    purge_orphans()


def compute_world_bounds():
    min_co = Vector((1e9, 1e9, 1e9))
    max_co = Vector((-1e9, -1e9, -1e9))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for obj in meshes:
        for corner in obj.bound_box:
            w = obj.matrix_world @ Vector(corner)
            min_co.x = min(min_co.x, w.x)
            min_co.y = min(min_co.y, w.y)
            min_co.z = min(min_co.z, w.z)
            max_co.x = max(max_co.x, w.x)
            max_co.y = max(max_co.y, w.y)
            max_co.z = max(max_co.z, w.z)
    return min_co, max_co, meshes


def normalize_roots(target_height: float) -> None:
    """Scale character cleanly to target_height grounded at Z=0, and bake scale=1.0 into Armature & Mesh."""
    bpy.context.view_layer.update()
    min_co, max_co, meshes = compute_world_bounds()
    if not meshes:
        return
    h = max_co.z - min_co.z
    if h < 1e-4:
        return
    scale = target_height / h
    roots = [o for o in bpy.context.scene.objects if o.parent is None]
    for r in roots:
        r.scale = (r.scale.x * scale, r.scale.y * scale, r.scale.z * scale)
    bpy.context.view_layer.update()

    min_co, max_co, _ = compute_world_bounds()
    cx = 0.5 * (min_co.x + max_co.x)
    cy = 0.5 * (min_co.y + max_co.y)
    dz = -min_co.z
    for r in roots:
        r.location.x -= cx
        r.location.y -= cy
        r.location.z += dz
    bpy.context.view_layer.update()

    # Apply scale & location cleanly to Armature + Mesh BEFORE any animation exists so Unity/Godot/glTF
    # receive exact scale=(1, 1, 1) and clean 1.80m world coordinates with zero parent-inverse drift!
    arm_objs = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    parent_map = {}
    for m in mesh_objs:
        if m.parent is not None:
            parent_map[m] = m.parent
            mw = m.matrix_world.copy()
            m.parent = None
            m.matrix_world = mw
    bpy.context.view_layer.update()

    for o in arm_objs + mesh_objs:
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        try:
            bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
        except Exception as e:
            print(f"[blender_export] Warning: transform_apply skipped on {o.name} ({e})", flush=True)
    bpy.context.view_layer.update()

    for m, par in parent_map.items():
        m.parent = par
        m.matrix_parent_inverse = Matrix.Identity(4)
    bpy.context.view_layer.update()


def polish_character_weights(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    """Game-ready weight post-processing pass:
    1. Dual-quaternion Preserve Volume on Armature modifier.
    2. Automatic skirt/dress detection -> inner-to-outer hem weight locking (eliminates red skirt
       poking through white apron / hem tearing) + smooth topological Laplacian weight blending
       across midline L/R boundary.
    3. Hair/head cleanup -> strips stray arm/forearm weights pulling long hair sideways.
    4. Forearm/wrist smooth falloff -> prevents candy-wrapper pinch during forearm pronation.
    5. Strict max-4 bone influences per vertex & weight normalization (Unity/glTF compliant).
    """
    me = mesh_obj.data
    nv = len(me.vertices)
    if nv == 0 or len(mesh_obj.vertex_groups) == 0:
        return

    for mod in mesh_obj.modifiers:
        if mod.type == "ARMATURE":
            mod.use_deform_preserve_volume = True

    vg_names = [vg.name for vg in mesh_obj.vertex_groups]
    name_to_idx = {name: i for i, name in enumerate(vg_names)}

    # Build dense per-vertex weight dict list & world positions
    mw = mesh_obj.matrix_world
    wco = np.array([mw @ v.co for v in me.vertices], dtype=np.float32)
    z_lo, z_hi = float(wco[:, 2].min()), float(wco[:, 2].max())
    H = max(z_hi - z_lo, 1e-4)
    zn = (wco[:, 2] - z_lo) / H
    cx = float(np.median(wco[:, 0]))

    weights: list[dict[int, float]] = []
    for v in me.vertices:
        d = {g.group: float(g.weight) for g in v.groups if g.weight > 1e-5}
        weights.append(d)

    # Group coincident 3D vertices (UV-split seam duplicates!) so adjacency & final weights are 100%
    # identical across UV seams — eliminates diamond/slit seam cracks on aprons, skirts, and limbs!
    pos_to_verts: dict[tuple[int, int, int], list[int]] = {}
    vert_to_uid: list[int] = [0] * nv
    uid_to_verts: list[list[int]] = []
    for vi in range(nv):
        key = (int(round(wco[vi, 0] * 10000)), int(round(wco[vi, 1] * 10000)), int(round(wco[vi, 2] * 10000)))
        grp = pos_to_verts.get(key)
        if grp is None:
            uid = len(uid_to_verts)
            grp = [vi]
            pos_to_verts[key] = grp
            uid_to_verts.append(grp)
        else:
            uid = vert_to_uid[grp[0]]
            grp.append(vi)
        vert_to_uid[vi] = uid

    # First synchronize existing weights across coincident UV-split vertices
    for grp in uid_to_verts:
        if len(grp) > 1:
            avg: dict[int, float] = {}
            inv = 1.0 / len(grp)
            for vi in grp:
                for g, w_val in weights[vi].items():
                    avg[g] = avg.get(g, 0.0) + w_val * inv
            for vi in grp:
                weights[vi] = dict(avg)

    # Build welded-position adjacency graph (bridging across UV seams!)
    n_unique = len(uid_to_verts)
    uid_adj_sets: list[set[int]] = [set() for _ in range(n_unique)]
    for e in me.edges:
        ua, ub = vert_to_uid[e.vertices[0]], vert_to_uid[e.vertices[1]]
        if ua != ub:
            uid_adj_sets[ua].add(ub)
            uid_adj_sets[ub].add(ua)
    adj: list[list[int]] = [[uid_to_verts[nb][0] for nb in uid_adj_sets[vert_to_uid[vi]]] for vi in range(nv)]

    def normalize_dict(d: dict[int, float], max_inf: int = 4) -> dict[int, float]:
        if not d:
            return d
        items = sorted(((k, v) for k, v in d.items() if v > 1e-5), key=lambda x: -x[1])[:max_inf]
        s = sum(v for _, v in items)
        if s <= 1e-8:
            return {}
        return {k: v / s for k, v in items}

    def sync_seams() -> None:
        for grp in uid_to_verts:
            if len(grp) > 1:
                avg: dict[int, float] = {}
                inv = 1.0 / len(grp)
                for vi in grp:
                    for g, w_val in weights[vi].items():
                        avg[g] = avg.get(g, 0.0) + w_val * inv
                normed = normalize_dict(avg, max_inf=4)
                for vi in grp:
                    weights[vi] = dict(normed)

    # --- A. Detect wide skirt / dress / robe ---
    # In bare legs / trousers, vertices between knees & mid-thigh (zn 0.24..0.46) have an empty gap at |x-cx| < 0.025*H.
    # A skirt / robe spans continuously across the midline |x-cx| < 0.03*H!
    mid_leg_band = (zn >= 0.24) & (zn <= 0.46)
    midline_leg_verts = np.nonzero(mid_leg_band & (np.abs(wco[:, 0] - cx) < 0.032 * H))[0]
    has_skirt = len(midline_leg_verts) >= max(25, int(0.0025 * nv))

    if has_skirt:
        hem_candidates = np.nonzero((zn >= 0.14) & (zn <= 0.45) & (np.abs(wco[:, 0] - cx) < 0.045 * H))[0]
        hem_zn = float(np.percentile(zn[hem_candidates], 3)) if len(hem_candidates) >= 15 else 0.20
        hem_zn = max(0.14, hem_zn - 0.015)

        skirt_mask = (zn >= hem_zn) & (zn <= 0.56)
        skirt_idxs = np.nonzero(skirt_mask)[0]

        # A1. Inner-to-outer spatial weight coupling (eliminates double-layer hem / apron poke-through!)
        kd = KDTree(len(skirt_idxs))
        for local_i, vi in enumerate(skirt_idxs):
            kd.insert(Vector(wco[vi]), local_i)
        kd.balance()

        radius_m = 0.032 * (H / 1.80)
        coupled = [dict(weights[vi]) for vi in skirt_idxs]
        for local_i, vi in enumerate(skirt_idxs):
            nbrs = kd.find_range(Vector(wco[vi]), radius_m)
            if len(nbrs) <= 1:
                continue
            acc: dict[int, float] = {}
            w_sum = 0.0
            for _co, n_local, dist in nbrs:
                n_vi = int(skirt_idxs[n_local])
                falloff = 1.0 - (dist / (radius_m + 1e-6))
                w_k = falloff * falloff
                w_sum += w_k
                for grp, val in weights[n_vi].items():
                    acc[grp] = acc.get(grp, 0.0) + val * w_k
            if w_sum > 1e-6:
                blended: dict[int, float] = {}
                for grp in set(weights[vi].keys()) | set(acc.keys()):
                    blended[grp] = 0.25 * weights[vi].get(grp, 0.0) + 0.75 * (acc.get(grp, 0.0) / w_sum)
                coupled[local_i] = normalize_dict(blended, max_inf=6)
        for local_i, vi in enumerate(skirt_idxs):
            weights[vi] = coupled[local_i]
        sync_seams()

        # A2. Topological Laplacian smoothing across welded skirt mesh (10 passes, stronger near midline)
        skirt_set = set(int(i) for i in skirt_idxs)
        for _ in range(10):
            next_w: dict[int, dict[int, float]] = {}
            for vi in skirt_idxs:
                vi = int(vi)
                nbs = [n for n in adj[vi] if n in skirt_set]
                if not nbs:
                    continue
                dx_n = abs(float(wco[vi, 0]) - cx) / H
                alpha = 0.75 if dx_n < 0.14 else 0.52
                acc: dict[int, float] = {}
                inv_n = 1.0 / len(nbs)
                for n in nbs:
                    for grp, val in weights[n].items():
                        acc[grp] = acc.get(grp, 0.0) + val * inv_n
                merged: dict[int, float] = {}
                for grp in set(weights[vi].keys()) | set(acc.keys()):
                    merged[grp] = (1.0 - alpha) * weights[vi].get(grp, 0.0) + alpha * acc.get(grp, 0.0)
                next_w[vi] = normalize_dict(merged, max_inf=6)
            for vi, d in next_w.items():
                weights[vi] = d
            sync_seams()

        # A3. Final spatial lock so inner hem & outer apron move in 100% unison
        for local_i, vi in enumerate(skirt_idxs):
            nbrs = kd.find_range(Vector(wco[vi]), radius_m * 0.9)
            if len(nbrs) <= 1:
                continue
            acc: dict[int, float] = {}
            w_sum = 0.0
            for _co, n_local, dist in nbrs:
                n_vi = int(skirt_idxs[n_local])
                falloff = 1.0 - (dist / (radius_m * 0.9 + 1e-6))
                w_k = falloff * falloff
                w_sum += w_k
                for grp, val in weights[n_vi].items():
                    acc[grp] = acc.get(grp, 0.0) + val * w_k
            if w_sum > 1e-6:
                coupled[local_i] = normalize_dict({g: v / w_sum for g, v in acc.items()}, max_inf=4)
        for local_i, vi in enumerate(skirt_idxs):
            weights[vi] = coupled[local_i]
        sync_seams()

        print(
            f"[blender_export] Weight polish: detected skirt (hem_zn={hem_zn:.2f}, {len(skirt_idxs):,} verts, "
            f"{n_unique:,} welded) -> applied seam-welded inner/outer coupling + 10-pass Laplacian blend",
            flush=True,
        )

    # --- B. Head / Long Hair weight cleanup (strictly ABOVE shoulders & collar so sleeves are untouched!) ---
    arm_bone_idxs = {
        name_to_idx[bn]
        for bn in ("LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand")
        if bn in name_to_idx
    }
    head_idx = name_to_idx.get("Head")
    neck_idx = name_to_idx.get("Neck")
    spine2_idx = name_to_idx.get("Spine2")
    hair_fixed = 0
    if arm_bone_idxs and head_idx is not None:
        # Use Neck bone Z (if present) + tight head width (<= 9.5% H) so puff sleeves at shoulders are NEVER touched!
        neck_b = arm_obj.data.bones.get("Neck")
        min_head_zn = ((arm_obj.matrix_world @ neck_b.head_local).z - z_lo) / H + 0.02 if neck_b else 0.855
        min_head_zn = max(0.845, min_head_zn)
        head_band = np.nonzero((zn >= min_head_zn) & (np.abs(wco[:, 0] - cx) <= 0.095 * H))[0]
        for vi in head_band:
            vi = int(vi)
            d = weights[vi]
            stolen = sum(d.pop(ai, 0.0) for ai in list(d.keys()) if ai in arm_bone_idxs)
            if stolen > 1e-4:
                hair_fixed += 1
                if zn[vi] >= min_head_zn + 0.025:
                    d[head_idx] = d.get(head_idx, 0.0) + stolen
                elif neck_idx is not None and spine2_idx is not None:
                    d[neck_idx] = d.get(neck_idx, 0.0) + 0.60 * stolen
                    d[spine2_idx] = d.get(spine2_idx, 0.0) + 0.40 * stolen
                else:
                    d[head_idx] = d.get(head_idx, 0.0) + stolen
                weights[vi] = normalize_dict(d, max_inf=4)
        sync_seams()

    # --- C. Forearm / Wrist smooth weight falloff (anti candy-wrapper pinch, seam-welded) ---
    wrist_verts: set[int] = set()
    for wn in ("LeftHand", "RightHand"):
        wb = arm_obj.data.bones.get(wn)
        if wb:
            wpos = arm_obj.matrix_world @ wb.head_local
            dists = np.linalg.norm(wco - np.array([wpos.x, wpos.y, wpos.z], dtype=np.float32), axis=1)
            for vi in np.nonzero(dists <= 0.065 * (H / 1.80))[0]:
                wrist_verts.add(int(vi))
    if wrist_verts:
        for _ in range(3):
            next_w = {}
            for vi in wrist_verts:
                nbs = adj[vi]
                if not nbs:
                    continue
                acc: dict[int, float] = {}
                inv_n = 1.0 / len(nbs)
                for n in nbs:
                    for grp, val in weights[n].items():
                        acc[grp] = acc.get(grp, 0.0) + val * inv_n
                merged = {}
                for grp in set(weights[vi].keys()) | set(acc.keys()):
                    merged[grp] = 0.55 * weights[vi].get(grp, 0.0) + 0.45 * acc.get(grp, 0.0)
                next_w[vi] = normalize_dict(merged, max_inf=4)
            for vi, d in next_w.items():
                weights[vi] = d
            sync_seams()

    # --- D. Final seam sync & write strictly normalized top-4 weights back to mesh vertex groups ---
    sync_seams()
    for vg in mesh_obj.vertex_groups:
        vg.remove(range(nv))
    vgs = mesh_obj.vertex_groups
    for vi in range(nv):
        d = normalize_dict(weights[vi], max_inf=4)
        for grp_idx, val in d.items():
            vgs[grp_idx].add([vi], val, "REPLACE")

    print(
        f"[blender_export] Weight polish complete: hair_cleaned={hair_fixed}, wrist_smoothed={len(wrist_verts)}, "
        "preserve_volume=True, max_influences=4",
        flush=True,
    )


def world_bone_rot(arm_obj: bpy.types.Object, bone_mat) -> Quaternion:
    return (arm_obj.matrix_world.to_3x3().normalized() @ bone_mat.to_3x3().normalized()).to_quaternion()


def build_orthonormal_frame(primary: Vector, secondary: Vector) -> Matrix | None:
    """Construct a right-handed 3x3 orthonormal basis with col0=primary, col1~secondary, col2=col0 x col1."""
    if primary.length < 1e-5 or secondary.length < 1e-5:
        return None
    e1 = primary.normalized()
    e3 = e1.cross(secondary)
    if e3.length < 1e-4:
        return None
    e3.normalize()
    e2 = e3.cross(e1).normalized()
    return Matrix((
        (e1.x, e2.x, e3.x),
        (e1.y, e2.y, e3.y),
        (e1.z, e2.z, e3.z),
    ))


def decompose_swing_twist(q: Quaternion, axis: Vector) -> tuple[Quaternion, Quaternion]:
    """Decompose unit quaternion q = q_swing @ q_twist where q_twist rotates strictly around `axis`."""
    ax = axis.normalized()
    v = Vector((q.x, q.y, q.z))
    proj = ax * v.dot(ax)
    q_twist = Quaternion((q.w, proj.x, proj.y, proj.z))
    if q_twist.magnitude < 1e-6:
        q_twist = Quaternion((1.0, 0.0, 0.0, 0.0))
    else:
        q_twist.normalize()
    if q_twist.w < 0.0:
        q_twist = -q_twist
    q_swing = q @ q_twist.inverted()
    q_swing.normalize()
    return q_swing, q_twist


def clean_clip_name(raw: str, fallback: str) -> str:
    s = re.sub(r"\s*\(\d+(\.\d+)?s\)\s*$", "", (raw or "").strip())
    s = re.sub(r"[^a-zA-Z0-9_\- ]+", "_", s).strip(" _")
    return s[:40] or fallback


def is_cyclic_clip(clip_name: str) -> bool:
    low = clip_name.lower()
    if any(k in low for k in ONESHOT_KEYWORDS):
        return False
    return any(k in low for k in LOOP_KEYWORDS)


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ground_and_loop_action(
    tgt_arm: bpy.types.Object,
    tgt_mesh: bpy.types.Object | None,
    act: bpy.types.Action,
    tgt_root_name: str,
    tgt_root_rest_q: Quaternion,
    avg_scale: float,
    clip_name: str,
    do_loop_blend: bool = True,
) -> tuple[float, float]:
    """1. Measure actual evaluated lowest-foot Z across the clip and shift Hips root Z so feet plant
          solidly on Z=0.000m (eliminating floating run/combat_idle or sinking death/attack).
       2. For cyclic clips (idle/walk/march/run/work), smoothly cross-blend the final ~18% window
          onto frame 1 so looping has <1 deg seam discontinuity.
    """
    tgt_arm.animation_data.action = act
    f_start = int(round(act.frame_range[0]))
    f_end = max(f_start + 1, int(round(act.frame_range[1])))
    n_frames = f_end - f_start + 1

    # --- 1. Seamless Cyclic Loop Blending (on bone quaternions + root location) ---
    loop_blended = False
    if do_loop_blend and is_cyclic_clip(clip_name) and n_frames >= 16:
        # Read all keyframes into memory per bone
        bone_quats: dict[str, list[Quaternion]] = {}
        root_locs: list[Vector] = []
        anim_bones = [
            pb.name for pb in tgt_arm.pose.bones
            if act.fcurves.find(f'pose.bones["{pb.name}"].rotation_quaternion', index=0) is not None
        ]
        for f in range(f_start, f_end + 1):
            bpy.context.scene.frame_set(f)
            bpy.context.view_layer.update()
            for bn in anim_bones:
                bone_quats.setdefault(bn, []).append(tgt_arm.pose.bones[bn].rotation_quaternion.copy())
            root_locs.append(tgt_arm.pose.bones[tgt_root_name].location.copy())

        blend_w = max(6, min(20, int(round(n_frames * 0.20))))
        ident = Quaternion((1.0, 0.0, 0.0, 0.0))

        # Apply smooth residual wrap-around error over the last `blend_w` frames so frame f_end == frame f_start
        for bn, qlist in bone_quats.items():
            q0 = qlist[0]
            q_last = qlist[-1]
            if q0.dot(q_last) < 0.0:
                q_last = -q_last
            q_err = q0 @ q_last.inverted()
            q_err.normalize()
            if q_err.w < 0.0:
                q_err = -q_err
            for k in range(blend_w):
                idx = n_frames - blend_w + k
                t = smoothstep((k + 1) / float(blend_w))
                q_corr = ident.slerp(q_err, t)
                q_new = (q_corr @ qlist[idx]).normalized()
                if idx > 0 and q_new.dot(qlist[idx - 1]) < 0.0:
                    q_new = -q_new
                qlist[idx] = q_new

            # Write back blended fcurves
            dp = f'pose.bones["{bn}"].rotation_quaternion'
            for comp in range(4):
                fc = act.fcurves.find(dp, index=comp)
                if fc:
                    for k in range(blend_w):
                        idx = n_frames - blend_w + k
                        frame_num = f_start + idx
                        fc.keyframe_points[idx].co = (frame_num, qlist[idx][comp])
                    fc.update()

        # Blend root location seamlessly as well
        loc_err = root_locs[0] - root_locs[-1]
        for k in range(blend_w):
            idx = n_frames - blend_w + k
            t = smoothstep((k + 1) / float(blend_w))
            root_locs[idx] = root_locs[idx] + loc_err * t
        dp_loc = f'pose.bones["{tgt_root_name}"].location'
        for comp in range(3):
            fc = act.fcurves.find(dp_loc, index=comp)
            if fc:
                for k in range(blend_w):
                    idx = n_frames - blend_w + k
                    fc.keyframe_points[idx].co = (f_start + idx, root_locs[idx][comp])
                fc.update()
        loop_blended = True

    # --- 2. Exact Floor Grounding (Z = 0.000m) ---
    min_z_after = 0.0
    if tgt_mesh is not None:
        deps = bpy.context.evaluated_depsgraph_get()
        sample_step = max(1, n_frames // 24)
        sample_frames = sorted(set(list(range(f_start, f_end + 1, sample_step)) + [f_start, f_end]))
        frame_min_zs: list[tuple[int, float]] = []
        for f in sample_frames:
            bpy.context.scene.frame_set(f)
            bpy.context.view_layer.update()
            eval_obj = tgt_mesh.evaluated_get(deps)
            eval_me = eval_obj.to_mesh()
            if len(eval_me.vertices) > 0:
                co = np.empty(len(eval_me.vertices) * 3, dtype=np.float32)
                eval_me.vertices.foreach_get("co", co)
                co = co.reshape(-1, 3)
                mw = np.array(eval_obj.matrix_world, dtype=np.float32)
                wz = co[:, 0] * mw[2, 0] + co[:, 1] * mw[2, 1] + co[:, 2] * mw[2, 2] + mw[2, 3]
                frame_min_zs.append((f, float(wz.min())))
            eval_obj.to_mesh_clear()

        if frame_min_zs:
            zs_only = [z for _, z in frame_min_zs]
            low_name = clip_name.lower()
            is_fall = any(k in low_name for k in ("death", "die", "fall", "collapse"))

            # For normal animations (idle/walk/run/attack/work), anchor grounded stance percentile to Z=0.
            # For death/fall, anchor start stance to Z=0 and clamp floor penetration to >= 0.
            if is_fall:
                base_shift = -frame_min_zs[0][1]
            else:
                base_shift = -float(np.percentile(zs_only, 10))

            dp_loc = f'pose.bones["{tgt_root_name}"].location'
            fcs = [act.fcurves.find(dp_loc, index=c) for c in range(3)]
            if all(fcs):
                # Apply global floor alignment shift to all root keyframes
                local_shift = tgt_root_rest_q.inverted() @ (Vector((0.0, 0.0, base_shift)) / max(avg_scale, 1e-5))
                n_kfs = len(fcs[0].keyframe_points)
                for idx in range(n_kfs):
                    for c in range(3):
                        fcs[c].keyframe_points[idx].co.y += local_shift[c]
                for fc in fcs:
                    fc.update()

                # On fall/death/attack clips, clamp any remaining below-floor penetration gently upward
                if is_fall or (min(zs_only) + base_shift) < -0.02:
                    # Sample every frame where floor penetration could occur
                    per_frame_lift = np.zeros(n_kfs, dtype=np.float32)
                    for idx in range(n_kfs):
                        f = int(round(fcs[0].keyframe_points[idx].co.x))
                        bpy.context.scene.frame_set(f)
                        bpy.context.view_layer.update()
                        eval_obj = tgt_mesh.evaluated_get(deps)
                        eval_me = eval_obj.to_mesh()
                        if len(eval_me.vertices) > 0:
                            co = np.empty(len(eval_me.vertices) * 3, dtype=np.float32)
                            eval_me.vertices.foreach_get("co", co)
                            co = co.reshape(-1, 3)
                            mw = np.array(eval_obj.matrix_world, dtype=np.float32)
                            wz = co[:, 0] * mw[2, 0] + co[:, 1] * mw[2, 1] + co[:, 2] * mw[2, 2] + mw[2, 3]
                            mz = float(wz.min())
                            if mz < -0.004:
                                per_frame_lift[idx] = -mz
                        eval_obj.to_mesh_clear()
                    if float(per_frame_lift.max()) > 0.004:
                        # Light 5-tap box smooth on lift curve so floor contact never pops
                        k = np.array([0.1, 0.2, 0.4, 0.2, 0.1], dtype=np.float32)
                        sm = np.convolve(np.pad(per_frame_lift, 2, mode="edge"), k, mode="valid")
                        lift_final = np.maximum(per_frame_lift, sm)
                        for idx in range(n_kfs):
                            if lift_final[idx] > 1e-4:
                                l_vec = tgt_root_rest_q.inverted() @ (Vector((0.0, 0.0, float(lift_final[idx]))) / max(avg_scale, 1e-5))
                                for c in range(3):
                                    fcs[c].keyframe_points[idx].co.y += l_vec[c]
                        for fc in fcs:
                            fc.update()
            min_z_after = min(zs_only) + base_shift

    # Measure final loop jump angle for telemetry
    bpy.context.scene.frame_set(f_start)
    bpy.context.view_layer.update()
    q_s = {pb.name: pb.rotation_quaternion.copy() for pb in tgt_arm.pose.bones}
    bpy.context.scene.frame_set(f_end)
    bpy.context.view_layer.update()
    max_loop = 0.0
    for pb in tgt_arm.pose.bones:
        max_loop = max(max_loop, math.degrees(q_s[pb.name].rotation_difference(pb.rotation_quaternion).angle))
    return min_z_after, max_loop if loop_blended else -max_loop


def retarget_fbx_to_armature(
    tgt_arm: bpy.types.Object,
    tgt_mesh: bpy.types.Object | None,
    fbx_path: Path,
    clip_name: str,
    do_loop_blend: bool = True,
):
    before_objs = set(bpy.data.objects)
    before_actions = set(bpy.data.actions)
    before_images = set(bpy.data.images)
    before_mats = set(bpy.data.materials)
    before_meshes = set(bpy.data.meshes)
    before_arms = set(bpy.data.armatures)

    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    new_objs = [o for o in bpy.data.objects if o not in before_objs]
    new_actions = [a for a in bpy.data.actions if a not in before_actions]

    def cleanup_temp(keep_action=None):
        for o in new_objs:
            if o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)
        for a in list(bpy.data.actions):
            if a not in before_actions and a != keep_action:
                a.use_fake_user = False
                bpy.data.actions.remove(a)
        for coll, before in (
            (bpy.data.meshes, before_meshes),
            (bpy.data.armatures, before_arms),
            (bpy.data.materials, before_mats),
            (bpy.data.images, before_images),
        ):
            for db in list(coll):
                if db not in before:
                    db.use_fake_user = False
                    try:
                        coll.remove(db)
                    except Exception:
                        pass

    src_arm = next((o for o in new_objs if o.type == "ARMATURE"), None)
    if src_arm is None or not src_arm.animation_data or not src_arm.animation_data.action:
        cleanup_temp()
        print(f"[blender_export] Skipping {fbx_path.name}: no animated armature found", flush=True)
        return None

    src_act = src_arm.animation_data.action
    f_start = int(round(src_act.frame_range[0]))
    f_end = max(f_start + 1, int(round(src_act.frame_range[1])))
    bpy.context.view_layer.update()

    # Build valid parent-before-child bone map (SMPL-X -> Mixamo, or same-name fallback)
    pairs: list[tuple[str, str]] = []
    for s_name, t_name in SMPLX_TO_MIXAMO:
        if s_name in src_arm.data.bones and t_name in tgt_arm.data.bones:
            pairs.append((s_name, t_name))
    if not pairs:
        def depth(b):
            d = 0
            while b.parent:
                d += 1
                b = b.parent
            return d
        for tb in sorted(tgt_arm.data.bones, key=depth):
            for cand in (tb.name, f"mixamorig:{tb.name}", tb.name.replace("mixamorig:", "")):
                if cand in src_arm.data.bones:
                    pairs.append((cand, tb.name))
                    break

    if not pairs:
        cleanup_temp()
        print(f"[blender_export] Skipping {fbx_path.name}: could not match skeleton bones", flush=True)
        return None

    src_rest_q: dict[str, Quaternion] = {}
    tgt_rest_q: dict[str, Quaternion] = {}
    rest_offset_q: dict[str, Quaternion] = {}

    for s_name, t_name in pairs:
        sb = src_arm.data.bones[s_name]
        tb = tgt_arm.data.bones[t_name]
        src_rest_q[s_name] = world_bone_rot(src_arm, sb.matrix_local)
        tgt_rest_q[t_name] = world_bone_rot(tgt_arm, tb.matrix_local)

        q_off = Quaternion((1.0, 0.0, 0.0, 0.0))
        if t_name in LIMB_DIR_CHILDREN:
            sc_name, tc_name = LIMB_DIR_CHILDREN[t_name]
            if sc_name in src_arm.data.bones and tc_name in tgt_arm.data.bones:
                s_p0 = src_arm.matrix_world @ sb.head_local
                s_p1 = src_arm.matrix_world @ src_arm.data.bones[sc_name].head_local
                t_p0 = tgt_arm.matrix_world @ tb.head_local
                t_p1 = tgt_arm.matrix_world @ tgt_arm.data.bones[tc_name].head_local
                d_src = s_p1 - s_p0
                d_tgt = t_p1 - t_p0
                if d_src.length > 1e-5 and d_tgt.length > 1e-5:
                    q_off = d_tgt.normalized().rotation_difference(d_src.normalized())
        rest_offset_q[t_name] = q_off

    # --- FULL 3D SWING + TWIST HAND & FOREARM ALIGNMENT ---
    # Fixes palm-forward vs palm-down rest-pose roll mismatch (~78 deg on Qwen T-pose concepts!)
    # and distributes 45% of axial pronation/supination smoothly onto the ForeArm so wrists never pinch!
    hand_specs = [
        ("L_Elbow", "L_Wrist", "L_Middle1", "L_Thumb1", "L_Pinky1",
         "LeftForeArm", "LeftHand", "LeftHandMiddle1", "LeftHandThumb1", "LeftHandPinky1"),
        ("R_Elbow", "R_Wrist", "R_Middle1", "R_Thumb1", "R_Pinky1",
         "RightForeArm", "RightHand", "RightHandMiddle1", "RightHandThumb1", "RightHandPinky1"),
    ]
    for s_elb, s_wri, s_mid, s_th, s_pk, t_fa, t_ha, t_mid, t_th, t_pk in hand_specs:
        needed_src = (s_elb, s_wri, s_mid, s_th, s_pk)
        needed_tgt = (t_fa, t_ha, t_mid, t_th, t_pk)
        if all(b in src_arm.data.bones for b in needed_src) and all(b in tgt_arm.data.bones for b in needed_tgt):
            s_w = src_arm.matrix_world @ src_arm.data.bones[s_wri].head_local
            s_m = src_arm.matrix_world @ src_arm.data.bones[s_mid].head_local
            s_t = src_arm.matrix_world @ src_arm.data.bones[s_th].head_local
            s_p = src_arm.matrix_world @ src_arm.data.bones[s_pk].head_local

            t_w = tgt_arm.matrix_world @ tgt_arm.data.bones[t_ha].head_local
            t_m = tgt_arm.matrix_world @ tgt_arm.data.bones[t_mid].head_local
            t_t = tgt_arm.matrix_world @ tgt_arm.data.bones[t_th].head_local
            t_p = tgt_arm.matrix_world @ tgt_arm.data.bones[t_pk].head_local

            r_src = build_orthonormal_frame(s_m - s_w, s_t - s_p)
            r_tgt = build_orthonormal_frame(t_m - t_w, t_t - t_p)
            if r_src is not None and r_tgt is not None:
                q_hand_full = (r_src @ r_tgt.transposed()).to_quaternion().normalized()
                if q_hand_full.w < 0.0:
                    q_hand_full = -q_hand_full
                rest_offset_q[t_ha] = q_hand_full

                # Extract axial palm twist relative to forearm swing and share 45% with ForeArm
                s_fa_axis = (s_w - (src_arm.matrix_world @ src_arm.data.bones[s_elb].head_local))
                if s_fa_axis.length > 1e-5 and t_fa in rest_offset_q:
                    q_fa_swing = rest_offset_q[t_fa]
                    q_rel = (q_hand_full @ q_fa_swing.inverted()).normalized()
                    _, q_twist = decompose_swing_twist(q_rel, s_fa_axis)
                    q_half_twist = Quaternion((1.0, 0.0, 0.0, 0.0)).slerp(q_twist, 0.45)
                    rest_offset_q[t_fa] = (q_half_twist @ q_fa_swing).normalized()

    # Fingers inherit their parent hand's full 3D Swing+Twist palm alignment cleanly
    for _, t_name in pairs:
        if t_name.startswith("LeftHand") and t_name != "LeftHand" and "LeftHand" in rest_offset_q:
            rest_offset_q[t_name] = rest_offset_q["LeftHand"].copy()
        elif t_name.startswith("RightHand") and t_name != "RightHand" and "RightHand" in rest_offset_q:
            rest_offset_q[t_name] = rest_offset_q["RightHand"].copy()

    # Scale root vertical bounce/drop by leg length ratio
    src_pelvis_b = src_arm.data.bones.get("Pelvis") or src_arm.data.bones.get(pairs[0][0])
    src_foot_b = src_arm.data.bones.get("L_Foot") or src_arm.data.bones.get("L_Ankle")
    tgt_hips_b = tgt_arm.data.bones.get("Hips") or tgt_arm.data.bones.get(pairs[0][1])
    tgt_foot_b = tgt_arm.data.bones.get("LeftToeBase") or tgt_arm.data.bones.get("LeftFoot")
    leg_scale = 1.0
    if src_pelvis_b and src_foot_b and tgt_hips_b and tgt_foot_b:
        src_leg = abs((src_arm.matrix_world @ src_pelvis_b.head_local).z - (src_arm.matrix_world @ src_foot_b.head_local).z)
        tgt_leg = abs((tgt_arm.matrix_world @ tgt_hips_b.head_local).z - (tgt_arm.matrix_world @ tgt_foot_b.head_local).z)
        if src_leg > 1e-4:
            leg_scale = tgt_leg / src_leg

    # Sample source root trajectory relative to SOURCE REST PELVIS Z (not frame 1!)
    src_root_name, tgt_root_name = pairs[0]
    src_rest_root_z = (src_arm.matrix_world @ src_arm.data.bones[src_root_name].head_local).z
    root_positions: dict[int, Vector] = {}
    for f in range(f_start, f_end + 1):
        bpy.context.scene.frame_set(f)
        bpy.context.view_layer.update()
        spb = src_arm.pose.bones[src_root_name]
        root_positions[f] = (src_arm.matrix_world @ spb.matrix).to_translation().copy()

    p0 = root_positions[f_start]
    p_end = root_positions[f_end]
    span = max(1, f_end - f_start)
    tgt_arm_scale = tgt_arm.matrix_world.to_scale()
    avg_scale = max(1e-5, (abs(tgt_arm_scale.x) + abs(tgt_arm_scale.y) + abs(tgt_arm_scale.z)) / 3.0)
    tgt_root_rest_q = tgt_rest_q[tgt_root_name]

    parent_rest_q: dict[str, Quaternion | None] = {}
    for _, t_name in pairs:
        tb = tgt_arm.data.bones[t_name]
        parent_rest_q[t_name] = world_bone_rot(tgt_arm, tb.parent.matrix_local) if tb.parent else None

    act = bpy.data.actions.new(name=clip_name)
    act.use_fake_user = True
    if not tgt_arm.animation_data:
        tgt_arm.animation_data_create()
    tgt_arm.animation_data.action = act

    for _, t_name in pairs:
        pb = tgt_arm.pose.bones[t_name]
        pb.rotation_mode = "QUATERNION"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

    prev_quats: dict[str, Quaternion] = {}
    for f in range(f_start, f_end + 1):
        bpy.context.scene.frame_set(f)
        bpy.context.view_layer.update()
        out_frame = f - f_start + 1

        cur_world_q: dict[str, Quaternion] = {}
        for s_name, t_name in pairs:
            spb = src_arm.pose.bones[s_name]
            tpb = tgt_arm.pose.bones[t_name]
            tb = tgt_arm.data.bones[t_name]

            q_src_cur = world_bone_rot(src_arm, spb.matrix)
            q_delta = q_src_cur @ src_rest_q[s_name].inverted()
            q_tgt_world = q_delta @ rest_offset_q[t_name] @ tgt_rest_q[t_name]

            if tb.parent is not None:
                p_name = tb.parent.name
                q_p_cur = cur_world_q.get(p_name)
                if q_p_cur is None:
                    q_p_cur = world_bone_rot(tgt_arm, tgt_arm.pose.bones[p_name].matrix)
                q_p_rest = parent_rest_q[t_name]
                q_local = tgt_rest_q[t_name].inverted() @ q_p_rest @ q_p_cur.inverted() @ q_tgt_world
            else:
                q_local = tgt_rest_q[t_name].inverted() @ q_tgt_world

            q_local.normalize()
            if t_name in prev_quats and q_local.dot(prev_quats[t_name]) < 0.0:
                q_local = -q_local
            prev_quats[t_name] = q_local.copy()
            cur_world_q[t_name] = q_tgt_world

            tpb.rotation_quaternion = q_local
            tpb.keyframe_insert(data_path="rotation_quaternion", frame=out_frame)

            if t_name == tgt_root_name:
                frac = (f - f_start) / span
                pf = root_positions[f]
                dx = ((pf.x - p0.x) - frac * (p_end.x - p0.x)) * leg_scale * 0.25
                dy = 0.0
                dz = (pf.z - src_rest_root_z) * leg_scale
                local_disp = tgt_root_rest_q.inverted() @ (Vector((dx, dy, dz)) / avg_scale)
                tpb.location = local_disp
                tpb.keyframe_insert(data_path="location", frame=out_frame)

    # Remove temporary source FBX objects, 4K textures, materials & stray actions immediately
    cleanup_temp(keep_action=act)

    # Post-process: seamless cyclic loop blending + exact floor grounding at Z=0.000m
    min_z_after, loop_deg = ground_and_loop_action(
        tgt_arm, tgt_mesh, act, tgt_root_name, tgt_root_rest_q, avg_scale, clip_name, do_loop_blend=do_loop_blend
    )
    loop_str = f"loop={loop_deg:.1f}deg" if loop_deg >= 0 else f"oneshot"
    print(
        f"[blender_export] Retargeted '{clip_name}' ({len(pairs)} bones, {f_end - f_start + 1}f @ 30fps, "
        f"floor={min_z_after:+.3f}m, {loop_str}) from {fbx_path.name}",
        flush=True,
    )
    return act


def gather_animation_entries(args: argparse.Namespace) -> list[tuple[str, Path]]:
    entries: list[tuple[str, Path]] = []
    if args.anims_json:
        jp = Path(args.anims_json)
        if jp.is_file():
            data = json.loads(jp.read_text(encoding="utf-8"))
            for idx, item in enumerate(data):
                p = Path(item["path"])
                if p.is_file():
                    entries.append((clean_clip_name(item.get("name", ""), f"motion_{idx + 1:02d}"), p))
    if not entries and args.anims_dir:
        ad = Path(args.anims_dir)
        if ad.is_dir():
            for idx, p in enumerate(sorted(ad.glob("*.fbx"))):
                entries.append((clean_clip_name(p.stem, f"motion_{idx + 1:02d}"), p))
    return entries


def main() -> None:
    args = parse_args()
    in_path = Path(args.input).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_ref = Path(args.textured_ref).resolve() if args.textured_ref else None
    hp_ref = Path(args.highpoly_ref).resolve() if args.highpoly_ref else None

    clear_scene()
    bpy.context.scene.render.fps = 30
    print(f"[blender_export] Importing character: {in_path}", flush=True)
    import_asset(in_path)
    remove_bone_shape_helpers()
    restore_pbr_textures_if_missing(tex_ref)

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for m in meshes:
        enforce_smooth_shading(m)

    # Normalize to clean 1.80m scale=(1,1,1) grounded at Z=0 BEFORE normal baking & retargeting
    normalize_roots(args.height)

    armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    main_mesh = meshes[0] if meshes else None
    main_arm = armatures[0] if armatures else None

    # Bake 2K Tangent-Space Normal Map from Direct3D-V3 high-poly sculpt (sharp eyelids, lips, hair, lace!)
    if main_mesh and hp_ref and not args.no_normal_bake:
        bake_normal_map_from_highpoly(main_mesh, hp_ref, tex_size=int(args.normal_size))

    # Game-ready skin weight polish pass (skirt/apron coupling, hair cleanup, wrist smoothing, max 4 inf)
    if main_mesh and main_arm and not args.no_weight_polish:
        polish_character_weights(main_mesh, main_arm)

    # Retarget all 08_anim motions onto the character armature as named clips
    retargeted_actions = []
    anim_entries = gather_animation_entries(args)
    if main_arm and anim_entries:
        used_names: dict[str, int] = {}
        for raw_name, fbx_path in anim_entries:
            c = used_names.get(raw_name, 0) + 1
            used_names[raw_name] = c
            clip_name = raw_name if c == 1 else f"{raw_name}_{c}"
            act = retarget_fbx_to_armature(
                main_arm, main_mesh, fbx_path, clip_name, do_loop_blend=(not args.no_loop_blend)
            )
            if act is not None:
                retargeted_actions.append(act)

        if retargeted_actions:
            if not main_arm.animation_data:
                main_arm.animation_data_create()
            main_arm.animation_data.action = None
            for act in retargeted_actions:
                track = main_arm.animation_data.nla_tracks.new()
                track.name = act.name
                track.strips.new(act.name, 1, act)
                track.mute = True
            # Prefer 'idle' or 'walk' as initial active clip when available
            default_act = next(
                (a for a in retargeted_actions if a.name.lower() in ("idle", "walk")),
                retargeted_actions[0],
            )
            main_arm.animation_data.action = default_act
            bpy.context.scene.frame_start = 1
            bpy.context.scene.frame_end = max(2, int(round(default_act.frame_range[1])))
            bpy.context.scene.frame_set(1)

    # Final orphan cleanup so zero 4K template FBX junk leaks into .blend / .glb / .fbx
    keep_acts = set(retargeted_actions)
    for a in list(bpy.data.actions):
        if a not in keep_acts:
            a.use_fake_user = False
            bpy.data.actions.remove(a)
    purge_orphans()

    total_verts = sum(len(m.data.vertices) for m in meshes)
    total_tris = sum(len(m.data.polygons) for m in meshes)
    total_bones = sum(len(a.data.bones) for a in armatures)
    print(
        f"[blender_export] Ready @ {args.height:.2f}m | meshes={len(meshes)} verts={total_verts:,} "
        f"polys={total_tris:,} bones={total_bones} textures={len(bpy.data.images)} "
        f"animations={len(retargeted_actions)} ({[a.name for a in retargeted_actions]})",
        flush=True,
    )

    glb_out = out_dir / f"{args.name}_game_ready.glb"
    fbx_out = out_dir / f"{args.name}_game_ready.fbx"
    blend_out = out_dir / f"{args.name}_scene.blend"

    bpy.ops.export_scene.gltf(
        filepath=str(glb_out),
        export_format="GLB",
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_skins=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_anim_slide_to_zero=True,
    )
    print(f"[blender_export] Exported GLB -> {glb_out} ({glb_out.stat().st_size / 1024:.1f} KB)", flush=True)

    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=False,
        bake_space_transform=False,
        add_leaf_bones=False,
        path_mode="COPY",
        embed_textures=True,
        bake_anim=bool(retargeted_actions),
        bake_anim_use_all_actions=True,
        bake_anim_use_nla_strips=False,
    )
    print(f"[blender_export] Exported FBX -> {fbx_out} ({fbx_out.stat().st_size / 1024:.1f} KB)", flush=True)

    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"[blender_export] Saved Blend -> {blend_out} ({blend_out.stat().st_size / 1024:.1f} KB)", flush=True)


if __name__ == "__main__":
    main()
