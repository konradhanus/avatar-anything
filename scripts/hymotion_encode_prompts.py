r"""Pre-encode HY-Motion text prompts in an isolated process (without DiT loaded).

Loads ONLY CLIP-L + Qwen3-8B GGUF (~8.5 GB total commit), encodes every uncached
prompt into <repo>/cache/hymotion_embeds/<hash>.pt (~1.5 MB each),
and exits cleanly so ComfyUI can run HYMotionDiT sampling with 0 MB text-encoder overhead.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

ROOT_DIR = Path(os.environ.get("AVATAR_ANYTHING_ROOT", str(Path(__file__).resolve().parent.parent)))
COMFY_DIR = Path(os.environ.get("COMFYUI_DIR", str(ROOT_DIR / "third_party_runtime" / "ComfyUI")))
CUSTOM_NODES_DIR = COMFY_DIR / "custom_nodes"
HYMOTION_DIR = CUSTOM_NODES_DIR / "ComfyUI-HyMotion"
CACHE_DIR = ROOT_DIR / "cache" / "hymotion_embeds"

if str(COMFY_DIR) not in sys.path:
    sys.path.insert(0, str(COMFY_DIR))


def cache_path_for(clip_name: str, llm_name: str, text: str) -> Path:
    key = hashlib.sha256(f"{clip_name}|{llm_name}|{text}".encode("utf-8")).hexdigest()[:24]
    return CACHE_DIR / f"{key}.pt"


def main() -> None:
    parser = argparse.ArgumentParser(description="Pre-encode HY-Motion prompts into disk cache")
    parser.add_argument("--prompts_json", required=True, help="JSON list of prompt strings")
    parser.add_argument("--clip_name", default="clip-vit-large-patch14.safetensors")
    parser.add_argument("--llm_name", default="Qwen3-8B-Q4_K_M.gguf")
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()

    prompts = json.loads(Path(args.prompts_json).read_text(encoding="utf-8"))
    if not isinstance(prompts, list):
        raise ValueError("prompts_json must contain a JSON list of strings")

    unique_prompts: list[str] = []
    seen: set[str] = set()
    for p in prompts:
        s = str(p)
        if s not in seen:
            seen.add(s)
            unique_prompts.append(s)

    missing = [p for p in unique_prompts if not cache_path_for(args.clip_name, args.llm_name, p).is_file()]
    if not missing:
        print(f"[hymotion_encode] All {len(unique_prompts)} prompt(s) already cached!", flush=True)
        return

    print(f"[hymotion_encode] Encoding {len(missing)}/{len(unique_prompts)} uncached prompt(s)...", flush=True)
    t0 = time.perf_counter()

    import torch
    import folder_paths
    import server as comfy_server

    # Provide a minimal PromptServer.instance stub for standalone CLI import of ComfyUI-HyMotion
    if not hasattr(comfy_server.PromptServer, "instance") or comfy_server.PromptServer.instance is None:
        class _DummyRoutes:
            def __getattr__(self, _name):
                def _decorator(*_a, **_kw):
                    return lambda fn: fn
                return _decorator
        class _DummyServer:
            routes = _DummyRoutes()
        comfy_server.PromptServer.instance = _DummyServer()

    # Register ComfyUI-HyMotion package dynamically (folder name contains hyphen)
    pkg_name = "comfyui_hymotion_pkg"
    spec = importlib.util.spec_from_file_location(pkg_name, str(HYMOTION_DIR / "__init__.py"))
    pkg_mod = importlib.util.module_from_spec(spec)
    pkg_mod.__path__ = [str(HYMOTION_DIR)]
    sys.modules[pkg_name] = pkg_mod
    spec.loader.exec_module(pkg_mod)

    nodes_mod = importlib.import_module(f"{pkg_name}.nodes_modular")

    # Ensure text encoder folders are registered identically to ComfyUI-HyMotion
    te_dirs = folder_paths.get_folder_paths("text_encoders")
    if "hymotion_text_encoders" not in folder_paths.folder_names_and_paths:
        folder_paths.folder_names_and_paths["hymotion_text_encoders"] = (
            list(te_dirs),
            folder_paths.supported_pt_extensions | {".gguf"},
        )

    loader = nodes_mod.HYMotionTextEncoderLoader()
    model = loader._load_text_encoder_eager(args.clip_name, args.llm_name, args.device)
    # Free unused lm_head (~500 MB) and flush CUDA allocator cache before encoding loop
    if hasattr(model, "llm_text_encoder") and hasattr(model.llm_text_encoder, "lm_head"):
        model.llm_text_encoder.lm_head = None
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    import gc
    batch_size = 8
    with torch.no_grad():
        for b_start in range(0, len(missing), batch_size):
            batch = missing[b_start : b_start + batch_size]
            t_p = time.perf_counter()
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            vtxt_b, ctxt_b, ctxt_len_b = model.encode(batch)
            for j, text in enumerate(batch):
                out_p = cache_path_for(args.clip_name, args.llm_name, text)
                torch.save(
                    {
                        "vtxt": torch.from_numpy(vtxt_b[j : j + 1].detach().cpu().float().numpy()).clone(),
                        "ctxt": torch.from_numpy(ctxt_b[j : j + 1].detach().cpu().float().numpy()).clone(),
                        "ctxt_length": torch.from_numpy(ctxt_len_b[j : j + 1].detach().cpu().numpy()).clone(),
                        "text": text,
                    },
                    str(out_p),
                )
                kb = out_p.stat().st_size / 1024.0
                print(
                    f"[hymotion_encode] [{b_start + j + 1}/{len(missing)}] Saved {out_p.name} ({kb:.1f} KB) | {text[:60]}",
                    flush=True,
                )
            del vtxt_b, ctxt_b, ctxt_len_b
            if hasattr(model, "_cache"):
                model._cache.clear()
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            print(f"[hymotion_encode] Batch of {len(batch)} encoded in {time.perf_counter() - t_p:.2f}s", flush=True)

    print(f"[hymotion_encode] DONE in {time.perf_counter() - t0:.1f}s!", flush=True)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
