"""Generate and strictly validate all 10 ComfyUI API JSON workflows against live /object_info.

Requires ComfyUI running on http://127.0.0.1:8189 (or --url).
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path
from typing import Any

WORKFLOWS_DIR = Path(__file__).resolve().parent.parent / "workflows_api"
BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"


def fetch_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def node_defaults(obj_info: dict[str, Any], class_type: str) -> dict[str, Any]:
    if class_type not in obj_info:
        raise KeyError(f"Node class '{class_type}' not registered in ComfyUI /object_info")
    schema = obj_info[class_type]
    req = schema.get("input", {}).get("required", {})
    inputs: dict[str, Any] = {}
    for key, spec in req.items():
        if not isinstance(spec, (list, tuple)) or not spec:
            continue
        t = spec[0]
        opts = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
        if isinstance(t, list):
            if "default" in opts and opts["default"] in t:
                inputs[key] = opts["default"]
            elif t:
                inputs[key] = t[0]
        elif t == "COMBO":
            choices = opts.get("options", [])
            if "default" in opts:
                inputs[key] = opts["default"]
            elif choices:
                inputs[key] = choices[0]
        elif t in ("INT", "FLOAT", "STRING", "BOOLEAN"):
            if "default" in opts:
                inputs[key] = opts["default"]
            elif t == "INT":
                inputs[key] = opts.get("min", 0)
            elif t == "FLOAT":
                inputs[key] = float(opts.get("min", 0.0))
            elif t == "STRING":
                inputs[key] = ""
            elif t == "BOOLEAN":
                inputs[key] = False
    return inputs


def make_node(obj_info: dict[str, Any], class_type: str, overrides: dict[str, Any], title: str | None = None) -> dict[str, Any]:
    inputs = node_defaults(obj_info, class_type)
    inputs.update(overrides)
    node: dict[str, Any] = {"class_type": class_type, "inputs": inputs}
    if title:
        node["_meta"] = {"title": title}
    return node


def pick_choice(obj_info: dict[str, Any], class_type: str, input_key: str, preferred: str, allow_pending: bool = False) -> Any:
    schema = obj_info[class_type]
    for group in ("required", "optional"):
        spec = schema.get("input", {}).get(group, {}).get(input_key)
        if not spec:
            continue
        choices = spec[0] if isinstance(spec[0], list) else (
            spec[1].get("options", []) if len(spec) > 1 and isinstance(spec[1], dict) else []
        )
        if not choices:
            return preferred
        if preferred in choices:
            return preferred
        norm_pref = str(preferred).replace("\\", "/").lower()
        for c in choices:
            if str(c).replace("\\", "/").lower() == norm_pref:
                return c
        for c in choices:
            if str(c).replace("\\", "/").lower().endswith(norm_pref):
                return c
        if allow_pending:
            return preferred
        raise ValueError(
            f"Choice '{preferred}' not found for {class_type}.{input_key}; available={choices[:10]}"
        )
    return preferred


def build_01_qwen_concept(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return {
        "1": make_node(oi, "UNETLoader", {
            "unet_name": pick_choice(oi, "UNETLoader", "unet_name", "qwen_image_2.1_int8_convrot.safetensors", pending),
            "weight_dtype": "default",
        }, "Load Qwen Image 2.1 INT8"),
        "2": make_node(oi, "CLIPLoader", {
            "clip_name": pick_choice(oi, "CLIPLoader", "clip_name", "qwen3vl_8b_int8_convrot.safetensors", pending),
            "type": "qwen_image",
        }, "Load Qwen3-VL 8B INT8"),
        "3": make_node(oi, "VAELoader", {
            "vae_name": pick_choice(oi, "VAELoader", "vae_name", "qwen_image_2.1_vae_bf16.safetensors", pending),
        }, "Load Qwen 2.1 VAE"),
        "4": make_node(oi, "ModelSamplingAuraFlow", {
            "model": ["1", 0],
            "shift": 3.1,
        }, "AuraFlow Shift"),
        "5": make_node(oi, "CLIPTextEncode", {
            "clip": ["2", 0],
            "text": "Full body game character concept art, neutral A-pose, facing forward, empty hands, crisp studio lighting, neutral solid light gray background, clean silhouette, PBR materials, 3D render quality",
        }, "Positive Prompt"),
        "6": make_node(oi, "CLIPTextEncode", {
            "clip": ["2", 0],
            "text": "blurry, cropped feet, weapon in hand, dynamic action pose, cluttered background, text, watermark",
        }, "Negative Prompt"),
        "7": make_node(oi, "EmptySD3LatentImage", {
            "width": 1024,
            "height": 1024,
            "batch_size": 1,
        }, "Latent 1024x1024"),
        "8": make_node(oi, "KSampler", {
            "model": ["4", 0],
            "positive": ["5", 0],
            "negative": ["6", 0],
            "latent_image": ["7", 0],
            "seed": 42,
            "steps": 28,
            "cfg": 4.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
        }, "KSampler"),
        "9": make_node(oi, "VAEDecode", {
            "samples": ["8", 0],
            "vae": ["3", 0],
        }, "VAE Decode"),
        "10": make_node(oi, "SaveImage", {
            "images": ["9", 0],
            "filename_prefix": "01_concept/concept_front",
        }, "Save Concept"),
    }


def _build_qwen_edit_2511(oi: dict[str, Any], prompt: str, prefix: str, use_multi_angle: bool, pending: bool) -> dict[str, Any]:
    wf: dict[str, Any] = {
        "1": make_node(oi, "UNETLoader", {
            "unet_name": pick_choice(oi, "UNETLoader", "unet_name", "qwen_image_edit_2511_int8_convrot.safetensors", pending),
            "weight_dtype": "default",
        }, "Load Qwen Image Edit 2511 INT8"),
        "2": make_node(oi, "CLIPLoader", {
            "clip_name": pick_choice(oi, "CLIPLoader", "clip_name", "qwen_2.5_vl_7b_fp8_scaled.safetensors", pending),
            "type": "qwen_image",
        }, "Load Qwen 2.5 VL 7B FP8"),
        "3": make_node(oi, "VAELoader", {
            "vae_name": pick_choice(oi, "VAELoader", "vae_name", "qwen_image_vae.safetensors", pending),
        }, "Load Qwen Image VAE"),
        "4": make_node(oi, "LoraLoaderModelOnly", {
            "model": ["1", 0],
            "lora_name": pick_choice(oi, "LoraLoaderModelOnly", "lora_name", "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", pending),
            "strength_model": 1.0,
        }, "Lightning 4-Step LoRA"),
    }
    model_src = ["4", 0]
    if use_multi_angle:
        wf["5"] = make_node(oi, "LoraLoaderModelOnly", {
            "model": ["4", 0],
            "lora_name": pick_choice(oi, "LoraLoaderModelOnly", "lora_name", "qwen-image-edit-2511-multiple-angles-lora.safetensors", pending),
            "strength_model": 1.0,
        }, "Multiple-Angles LoRA")
        model_src = ["5", 0]

    wf.update({
        "6": make_node(oi, "ModelSamplingAuraFlow", {
            "model": model_src,
            "shift": 3.1,
        }, "AuraFlow Shift"),
        "7": make_node(oi, "CFGNorm", {
            "model": ["6", 0],
            "strength": 1.0,
        }, "CFG Norm"),
        "8": make_node(oi, "LoadImage", {
            "image": "concept_front.png",
        }, "Load Source Concept"),
        "9": make_node(oi, "FluxKontextImageScale", {
            "image": ["8", 0],
        }, "Scale Image"),
        "10": make_node(oi, "TextEncodeQwenImageEditPlus", {
            "clip": ["2", 0],
            "prompt": prompt,
            "vae": ["3", 0],
            "image1": ["9", 0],
        }, "Positive Edit Prompt"),
        "11": make_node(oi, "TextEncodeQwenImageEditPlus", {
            "clip": ["2", 0],
            "prompt": "",
            "vae": ["3", 0],
            "image1": ["9", 0],
        }, "Negative Edit Prompt"),
        "12": make_node(oi, "FluxKontextMultiReferenceLatentMethod", {
            "conditioning": ["10", 0],
            "reference_latents_method": "index_timestep_zero",
        }, "Ref Method Pos"),
        "13": make_node(oi, "FluxKontextMultiReferenceLatentMethod", {
            "conditioning": ["11", 0],
            "reference_latents_method": "index_timestep_zero",
        }, "Ref Method Neg"),
        "14": make_node(oi, "VAEEncode", {
            "pixels": ["9", 0],
            "vae": ["3", 0],
        }, "Encode Reference Latent"),
        "15": make_node(oi, "KSampler", {
            "model": ["7", 0],
            "positive": ["12", 0],
            "negative": ["13", 0],
            "latent_image": ["14", 0],
            "seed": 42,
            "steps": 4,
            "cfg": 1.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
        }, "KSampler 4-Step"),
        "16": make_node(oi, "VAEDecode", {
            "samples": ["15", 0],
            "vae": ["3", 0],
        }, "VAE Decode"),
        "17": make_node(oi, "SaveImage", {
            "images": ["16", 0],
            "filename_prefix": prefix,
        }, "Save Edited View"),
    })
    return wf


def build_02_qwen_turnaround(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return _build_qwen_edit_2511(
        oi,
        prompt="<sks> back view eye-level shot medium shot, keep exact character outfit, proportions, A-pose, and neutral studio background",
        prefix="02_turnaround/view_back",
        use_multi_angle=True,
        pending=pending,
    )


def build_02b_qwen_head_upscale(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return _build_qwen_edit_2511(
        oi,
        prompt="Ultra crisp close-up enhancement of the character's head, face, hair, and eyes, preserving exact identity and neutral studio lighting",
        prefix="02b_head_upscale/head_detail",
        use_multi_angle=False,
        pending=pending,
    )


def build_03_vecshape_coarse(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return {
        "1": make_node(oi, "LoadImage", {
            "image": "concept_front.png",
        }, "Load Front Concept"),
        "2": make_node(oi, "LoadBackgroundRemovalModel", {
            "bg_removal_name": pick_choice(oi, "LoadBackgroundRemovalModel", "bg_removal_name", "birefnet.safetensors", pending),
        }, "Load BiRefNet"),
        "3": make_node(oi, "RemoveBackground", {
            "bg_removal_model": ["2", 0],
            "image": ["1", 0],
        }, "Remove Background Mask"),
        "4": make_node(oi, "VecShapeModelLoader", {
            "model": pick_choice(oi, "VecShapeModelLoader", "model", "VecShape_int8", pending),
        }, "Load VecShape INT8"),
        "5": make_node(oi, "VecShapeSampler", {
            "vecshape_model": ["4", 0],
            "image": ["1", 0],
            "mask": ["3", 0],
            "seed": 42,
            "steps": 50,
            "guidance_scale": 5.0,
        }, "VecShape Sample"),
        "6": make_node(oi, "VecShapeDecode", {
            "vecshape_model": ["4", 0],
            "latents": ["5", 0],
        }, "VecShape Decode Mesh"),
        "7": make_node(oi, "SaveGLB", {
            "mesh": ["6", 0],
            "filename_prefix": "03_vecshape/coarse_mesh",
        }, "Save Coarse GLB"),
    }


def build_04_direct3d_v3_multiview(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return {
        "1": make_node(oi, "LoadBackgroundRemovalModel", {
            "bg_removal_name": pick_choice(oi, "LoadBackgroundRemovalModel", "bg_removal_name", "birefnet.safetensors", pending),
        }, "Load BiRefNet"),
        "2": make_node(oi, "LoadImage", {"image": "view_front.png"}, "Front Image"),
        "3": make_node(oi, "LoadImage", {"image": "view_back.png"}, "Back Image"),
        "4": make_node(oi, "LoadImage", {"image": "view_left.png"}, "Left Image"),
        "5": make_node(oi, "LoadImage", {"image": "view_right.png"}, "Right Image"),
        "6": make_node(oi, "RemoveBackground", {"bg_removal_model": ["1", 0], "image": ["2", 0]}, "Mask Front"),
        "7": make_node(oi, "RemoveBackground", {"bg_removal_model": ["1", 0], "image": ["3", 0]}, "Mask Back"),
        "8": make_node(oi, "RemoveBackground", {"bg_removal_model": ["1", 0], "image": ["4", 0]}, "Mask Left"),
        "9": make_node(oi, "RemoveBackground", {"bg_removal_model": ["1", 0], "image": ["5", 0]}, "Mask Right"),
        "10": make_node(oi, "UTXLoadMeshV2", {
            "file_path": r"./runs/demo\03_vecshape\coarse_mesh.glb",
            "copy_uvs": False,
        }, "Load Coarse Mesh"),
        "11": make_node(oi, "Direct3DRefineMultiviewClean", {
            "coarse_mesh": ["10", 0],
            "image": ["2", 0],
            "foreground_mask": ["6", 0],
            "back_image": ["3", 0],
            "back_mask": ["7", 0],
            "left_image": ["4", 0],
            "left_mask": ["8", 0],
            "right_image": ["5", 0],
            "right_mask": ["9", 0],
            "resolution": 1536,
            "steps": 16,
            "guidance": 4.0,
            "max_tokens": 150000,
            "token_fit": "shrink_to_fit",
            "seed": 42,
            "offline": True,
            "output_prefix": "Direct3D_refined",
            "file_format": "glb",
            "stage_mode": "cascade",
        }, "Direct3D-V3 Multiview 1536"),
    }


def build_05_watertight_lodtailor(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return {
        "1": make_node(oi, "UTXLoadMeshV2", {
            "file_path": r"./runs/demo\04_direct3d_v3\refined_mesh.glb",
            "copy_uvs": False,
        }, "Load High-Poly Mesh"),
        "2": make_node(oi, "WTiVoNativeMeshToMesh", {
            "mesh": ["1", 0],
            "input_res": 768,
            "final_res": 768,
            "proxy_points": 4000000,
            "threads": 16,
            "faithc_component_mode": "largest",
        }, "WTiVo Watertight"),
        "3": make_node(oi, "LODTailorTheMeshTrimmer", {
            "mesh": ["2", 0],
            "blender_path": BLENDER_EXE,
            "target_tris": 12000,
        }, "LODTailor Mesh Trimmer"),
        "7": make_node(oi, "SaveGLB", {
            "mesh": ["3", 0],
            "filename_prefix": "05_cleanup/watertight_lowpoly",
        }, "Save Clean GLB"),
    }


def build_05b_lato2_retopo(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return {
        "1": make_node(oi, "UTXLoadMeshV2", {
            "file_path": r"./runs/demo\05_cleanup\watertight_lowpoly.glb",
            "copy_uvs": False,
        }, "Load Clean Mesh"),
        "2": make_node(oi, "LATO2Remesh", {
            "mesh": ["1", 0],
            "vertex_count": 4500,
            "seed": 42,
        }, "LATO.2 AI Retopo"),
        "3": make_node(oi, "SaveGLB", {
            "mesh": ["2", 0],
            "filename_prefix": "05b_retopo/lato2_retopo",
        }, "Save LATO.2 GLB"),
    }


def build_06_ultratex_flux2_klein(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return {
        "1": make_node(oi, "LoadImage", {"image": "concept_front.png"}, "Load Concept"),
        "2": make_node(oi, "LoadBackgroundRemovalModel", {
            "bg_removal_name": pick_choice(oi, "LoadBackgroundRemovalModel", "bg_removal_name", "birefnet.safetensors", pending),
        }, "Load BiRefNet"),
        "3": make_node(oi, "RemoveBackground", {"bg_removal_model": ["2", 0], "image": ["1", 0]}, "Remove BG Mask"),
        "4": make_node(oi, "UTXLoadMeshV2", {
            "file_path": r"./runs/demo\05b_retopo\lato2_retopo.glb",
            "copy_uvs": False,
        }, "Load Retopo Mesh"),
        "5": make_node(oi, "UTXUnwrapMeshUVV25", {
            "mesh": ["4", 0],
            "atlas_size": 2048,
        }, "Auto UV Unwrap"),
        "6": make_node(oi, "UTXPrepareTextureV25", {
            "mesh": ["5", 0],
            "reference": ["1", 0],
            "mask": ["3", 0],
            "normal_view_resolution": 1024,
        }, "Prepare UltraTex Conditioning"),
        "7": make_node(oi, "UnetLoaderGGUF", {
            "unet_name": pick_choice(oi, "UnetLoaderGGUF", "unet_name", "flux-2-klein-base-9b-Q4_0.gguf", pending),
        }, "Load FLUX.2 Klein 9B Q4_0"),
        "8": make_node(oi, "CLIPLoaderGGUF", {
            "clip_name": pick_choice(oi, "CLIPLoaderGGUF", "clip_name", "Qwen3-8B-Q4_K_M.gguf", pending),
            "type": "flux2",
        }, "Load Qwen3-8B GGUF"),
        "9": make_node(oi, "VAELoader", {
            "vae_name": pick_choice(oi, "VAELoader", "vae_name", "flux2-vae.safetensors", pending),
        }, "Load FLUX2 VAE"),
        "10": make_node(oi, "UTXTextEncode", {"clip": ["8", 0], "text": ""}, "Pos Text"),
        "11": make_node(oi, "UTXTextEncode", {"clip": ["8", 0], "text": ""}, "Neg Text"),
        "12": make_node(oi, "UTXGenerateTextureViewsV23", {
            "source": ["6", 0],
            "model": ["7", 0],
            "vae": ["9", 0],
            "positive": ["10", 0],
            "negative": ["11", 0],
            "lora_name": pick_choice(oi, "UTXGenerateTextureViewsV23", "lora_name", "ultratex_flux2.safetensors", pending),
            "decoder_name": pick_choice(oi, "UTXGenerateTextureViewsV23", "decoder_name", "ultratex_flux2_decoder.pt", pending),
            "task": "albedo",
            "view_resolution": 1024,
            "view_count": 10,
            "seed": 42,
            "steps": 20,
        }, "UltraTex Albedo 10-View"),
        "13": make_node(oi, "UTXGenerateTextureViewsV23", {
            "source": ["6", 0],
            "model": ["7", 0],
            "vae": ["9", 0],
            "positive": ["10", 0],
            "negative": ["11", 0],
            "lora_name": pick_choice(oi, "UTXGenerateTextureViewsV23", "lora_name", "ultratex_flux2_mr.safetensors", pending),
            "decoder_name": pick_choice(oi, "UTXGenerateTextureViewsV23", "decoder_name", "ultratex_flux2_decoder.pt", pending),
            "task": "mr",
            "view_resolution": 1024,
            "view_count": 10,
            "seed": 42,
            "steps": 16,
            "extra_steps": 12,
        }, "UltraTex Metallic/Roughness"),
        "14": make_node(oi, "UTXFastSurfaceTextureBaker", {
            "albedo_setup": ["12", 3],
            "albedo_views": ["12", 0],
            "mr_setup": ["13", 3],
            "mr_views": ["13", 0],
            "texture_size": 2048,
        }, "Fast Surface PBR Baker 2K"),
        "15": make_node(oi, "SaveGLB", {
            "mesh": ["14", 1],
            "filename_prefix": "06_texture/textured_character",
        }, "Save Textured GLB"),
    }


def build_07_skintokens_rig(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return {
        "1": make_node(oi, "UTXLoadMeshV2", {
            "file_path": r"./runs/demo\06_texture\textured_character.glb",
            "copy_uvs": True,
        }, "Load Textured Mesh"),
        "2": make_node(oi, "SkinTokensModelLoader", {
            "model_name": pick_choice(oi, "SkinTokensModelLoader", "model_name", "skintokens_int8_convrot.safetensors", pending),
        }, "Load SkinTokens INT8"),
        "3": make_node(oi, "SkinTokensGenerator", {
            "model": ["2", 0],
            "model_3d": ["1", 0],
            "seed": 42,
            "bone_names": "mixamo",
            "skeleton_style": "articulation",
        }, "SkinTokens Auto-Rig"),
        "4": make_node(oi, "SaveGLB", {
            "mesh": ["3", 0],
            "filename_prefix": "07_rig/rigged_character",
        }, "Save Rigged GLB"),
    }


def build_08_hymotion_anim(oi: dict[str, Any], pending: bool) -> dict[str, Any]:
    return {
        "1": make_node(oi, "HYMotionDiTLoader", {
            "model_name": pick_choice(oi, "HYMotionDiTLoader", "model_name", "HY-Motion-1.0", pending),
            "device": "cuda",
        }, "Load HY-Motion 1.0 DiT"),
        "2": make_node(oi, "HYMotionTextEncoderLoader", {
            "clip_name": pick_choice(oi, "HYMotionTextEncoderLoader", "clip_name", "clip-vit-large-patch14.safetensors", pending),
            "llm_name": pick_choice(oi, "HYMotionTextEncoderLoader", "llm_name", "Qwen3-8B-Q4_K_M.gguf", pending),
            "device": "cuda",
        }, "Load CLIP + Qwen3-8B GGUF"),
        "3": make_node(oi, "HYMotionTextEncode", {
            "text_encoder": ["2", 0],
            "text": "A person walks forward at a steady pace and comes to a stop.",
        }, "Encode Motion Prompt"),
        "4": make_node(oi, "HYMotionSampler", {
            "dit_model": ["1", 0],
            "text_embeds": ["3", 0],
            "duration": 3.0,
            "seed": 42,
        }, "Sample Motion"),
        "5": make_node(oi, "HYMotionModularExportFBX", {
            "motion_data": ["4", 0],
            "template_name": "boy_Rigging_smplx_tex.fbx",
            "fps": 30.0,
            "output_dir": "08_anim",
            "filename_prefix": "walk_cycle",
        }, "Export Motion FBX"),
    }


def validate_workflow(name: str, wf: dict[str, Any], oi: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for nid, node in wf.items():
        ct = node["class_type"]
        if ct not in oi:
            errors.append(f"[{name}] node {nid}: unknown class_type '{ct}'")
            continue
        schema = oi[ct]
        req = schema.get("input", {}).get("required", {})
        opt = schema.get("input", {}).get("optional", {})
        all_known = set(req.keys()) | set(opt.keys())
        inputs = node["inputs"]
        for rkey in req:
            if rkey not in inputs:
                errors.append(f"[{name}] node {nid} ({ct}): missing required input '{rkey}'")
        for ikey, ival in inputs.items():
            if ikey not in all_known:
                errors.append(f"[{name}] node {nid} ({ct}): unknown input '{ikey}' (valid: {sorted(all_known)})")
                continue
            if isinstance(ival, list) and len(ival) == 2 and isinstance(ival[0], str) and isinstance(ival[1], int):
                src_id, src_slot = ival
                if src_id not in wf:
                    errors.append(f"[{name}] node {nid} ({ct}).{ikey}: broken link to missing node '{src_id}'")
                else:
                    src_ct = wf[src_id]["class_type"]
                    outs = oi.get(src_ct, {}).get("output", [])
                    if src_slot >= len(outs):
                        errors.append(f"[{name}] node {nid} ({ct}).{ikey}: slot {src_slot} out of range for {src_ct} ({outs})")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8189", help="Running ComfyUI base URL")
    parser.add_argument("--allow-pending-models", action="store_true", help="Allow model names still downloading")
    args = parser.parse_args()

    oi = fetch_json(f"{args.url}/object_info")
    print(f"[INFO] Loaded {len(oi)} registered ComfyUI node classes from {args.url}", flush=True)

    WORKFLOWS_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        ("01_qwen_concept.json", build_01_qwen_concept),
        ("02_qwen_turnaround.json", build_02_qwen_turnaround),
        ("02b_qwen_head_upscale.json", build_02b_qwen_head_upscale),
        ("03_vecshape_coarse.json", build_03_vecshape_coarse),
        ("04_direct3d_v3_multiview.json", build_04_direct3d_v3_multiview),
        ("05_watertight_lodtailor.json", build_05_watertight_lodtailor),
        ("05b_lato2_retopo.json", build_05b_lato2_retopo),
        ("06_ultratex_flux2_klein.json", build_06_ultratex_flux2_klein),
        ("07_skintokens_rig.json", build_07_skintokens_rig),
        ("08_hymotion_anim.json", build_08_hymotion_anim),
    ]

    all_errors: list[str] = []
    for filename, fn in builders:
        try:
            wf = fn(oi, args.allow_pending_models)
            errs = validate_workflow(filename, wf, oi)
            out_path = WORKFLOWS_DIR / filename
            out_path.write_text(json.dumps(wf, indent=2) + "\n", encoding="utf-8")
            if errs:
                all_errors.extend(errs)
                print(f"[WARN] {filename} written with {len(errs)} schema issue(s)")
            else:
                print(f"[OK]   {filename} ({len(wf)} nodes, schema-verified)")
        except Exception as e:
            all_errors.append(f"[{filename}] BUILD ERROR: {e}")
            print(f"[FAIL] {filename}: {e}")

    if all_errors:
        print("\n=== VALIDATION ERRORS ===")
        for e in all_errors:
            print(" ", e)
        return 1
    print("\nALL 10 WORKFLOWS EXPORTED & STRICTLY SCHEMA-VERIFIED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
