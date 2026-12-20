#!/usr/bin/env python3
"""Avatar Anything — Hardware-Aware Interactive Installer & Configurator.

Automatically detects your GPU(s), VRAM, RAM, and Blender installation, lets you
choose your exact hardware profile (8 GB / 12 GB / 16 GB / 24 GB / Dual-GPU 48 GB /
Apple Silicon or Remote GPU) and license track (Commercial-Safe Apache/MIT vs Full
Research), generates pipeline_config.json + launcher scripts, and optionally installs
external third-party runtimes (ComfyUI, custom nodes, and model weights) separately
under their respective upstream licenses.

Usage:
    python installer/setup_avatar_anything.py
    python installer/setup_avatar_anything.py --profile single_16gb --track commercial_safe --non-interactive
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PROFILES_PATH = Path(__file__).resolve().parent / "hardware_profiles.json"
CONFIG_OUT = REPO_ROOT / "pipeline_config.json"


def load_profiles() -> dict[str, Any]:
    return json.loads(PROFILES_PATH.read_text(encoding="utf-8"))


def detect_nvidia_gpus() -> list[dict[str, Any]]:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=index,name,memory.total", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        )
        gpus = []
        for line in out.strip().splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3:
                vram_gb = round(int(parts[2]) / 1024.0, 1)
                gpus.append({"index": int(parts[0]), "name": parts[1], "vram_gb": vram_gb})
        return gpus
    except Exception:
        return []


def detect_blender() -> str | None:
    found = shutil.which("blender")
    if found:
        return found
    if sys.platform == "win32":
        for ver in ("4.2", "4.3", "4.4", "4.1"):
            cand = Path(rf"C:\Program Files\Blender Foundation\Blender {ver}\blender.exe")
            if cand.is_file():
                return str(cand)
    elif sys.platform == "darwin":
        cand = Path("/Applications/Blender.app/Contents/MacOS/Blender")
        if cand.is_file():
            return str(cand)
    return None


def recommend_profile(gpus: list[dict[str, Any]]) -> str:
    if not gpus:
        return "apple_or_remote"
    total_vram = sum(g["vram_gb"] for g in gpus)
    max_vram = max(g["vram_gb"] for g in gpus)
    if len(gpus) >= 2 and total_vram >= 40 and max_vram >= 20:
        return "dual_48gb"
    if max_vram >= 22:
        return "single_24gb"
    if max_vram >= 15:
        return "single_16gb"
    if max_vram >= 11:
        return "single_12gb"
    if max_vram >= 7:
        return "single_8gb"
    return "apple_or_remote"


def prompt_choice(prompt: str, options: list[tuple[str, str]], default_idx: int = 0) -> str:
    print(f"\n{prompt}")
    for i, (key, label) in enumerate(options, 1):
        mark = " (recommended)" if (i - 1) == default_idx else ""
        print(f"  [{i}] {label}{mark}")
    while True:
        raw = input(f"\nSelect [1-{len(options)}] (Enter = {default_idx + 1}): ").strip()
        if not raw:
            return options[default_idx][0]
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1][0]
        print("Invalid selection. Please enter a valid number.")


def prompt_yes_no(prompt: str, default: bool = False) -> bool:
    hint = "Y/n" if default else "y/N"
    raw = input(f"{prompt} [{hint}]: ").strip().lower()
    if not raw:
        return default
    return raw in ("y", "yes", "tak", "t")


def write_launchers(comfy_dir: Path, profile: dict[str, Any], comfy_py: Path) -> None:
    is_win = sys.platform == "win32"
    venv_py = REPO_ROOT / ".venv" / ("Scripts/python.exe" if is_win else "bin/python")
    studio_py = str(venv_py if venv_py.is_file() else Path(sys.executable))
    flags = profile["comfy_flags"]

    if is_win:
        # ComfyUI GPU0 launcher
        gpu0_bat = REPO_ROOT / "start_comfyui_gpu0.bat"
        gpu0_bat.write_text(
            f"@echo off\n"
            f"set HF_HUB_DISABLE_XET=1\n"
            f"set PYTHONUTF8=1\n"
            f"set CUDA_VISIBLE_DEVICES=0\n"
            f"cd /d \"{comfy_dir}\"\n"
            f"\"{comfy_py}\" main.py --listen 127.0.0.1 --port 8189 --cuda-device 0 {flags}\n",
            encoding="utf-8",
        )
        if profile["workers"] >= 2:
            gpu1_bat = REPO_ROOT / "start_comfyui_gpu1.bat"
            gpu1_bat.write_text(
                f"@echo off\n"
                f"set HF_HUB_DISABLE_XET=1\n"
                f"set PYTHONUTF8=1\n"
                f"set CUDA_VISIBLE_DEVICES=1\n"
                f"cd /d \"{comfy_dir}\"\n"
                f"\"{comfy_py}\" main.py --listen 127.0.0.1 --port 8190 --cuda-device 1 {flags}\n",
                encoding="utf-8",
            )
        studio_bat = REPO_ROOT / "start_avatar_anything.bat"
        studio_bat.write_text(
            f"@echo off\n"
            f"set AVATAR_ANYTHING_ROOT={REPO_ROOT}\n"
            f"set COMFYUI_DIR={comfy_dir}\n"
            f"echo [Avatar Anything] Starting Studio UI on http://127.0.0.1:8765 (MCP: http://127.0.0.1:8765/mcp)\n"
            f"start \"\" \"http://127.0.0.1:8765\"\n"
            f"\"{studio_py}\" \"{REPO_ROOT / 'runner' / 'server.py'}\" --host 127.0.0.1 --port 8765\n",
            encoding="utf-8",
        )
        print(f"[OK] Created launcher: {studio_bat.name}")
    else:
        gpu0_sh = REPO_ROOT / "start_comfyui_gpu0.sh"
        gpu0_sh.write_text(
            f"#!/usr/bin/env bash\nset -e\nexport HF_HUB_DISABLE_XET=1\nexport CUDA_VISIBLE_DEVICES=0\n"
            f"cd \"{comfy_dir}\"\nexec \"{comfy_py}\" main.py --listen 127.0.0.1 --port 8189 --cuda-device 0 {flags}\n",
            encoding="utf-8",
        )
        os.chmod(gpu0_sh, 0o755)
        if profile["workers"] >= 2:
            gpu1_sh = REPO_ROOT / "start_comfyui_gpu1.sh"
            gpu1_sh.write_text(
                f"#!/usr/bin/env bash\nset -e\nexport HF_HUB_DISABLE_XET=1\nexport CUDA_VISIBLE_DEVICES=1\n"
                f"cd \"{comfy_dir}\"\nexec \"{comfy_py}\" main.py --listen 127.0.0.1 --port 8190 --cuda-device 1 {flags}\n",
                encoding="utf-8",
            )
            os.chmod(gpu1_sh, 0o755)
        studio_sh = REPO_ROOT / "start_avatar_anything.sh"
        studio_sh.write_text(
            f"#!/usr/bin/env bash\nset -e\nexport AVATAR_ANYTHING_ROOT=\"{REPO_ROOT}\"\nexport COMFYUI_DIR=\"{comfy_dir}\"\n"
            f"echo \"[Avatar Anything] Studio UI -> http://127.0.0.1:8765  |  MCP -> http://127.0.0.1:8765/mcp\"\n"
            f"exec \"{studio_py}\" \"{REPO_ROOT / 'runner' / 'server.py'}\" --host 127.0.0.1 --port 8765\n",
            encoding="utf-8",
        )
        os.chmod(studio_sh, 0o755)
        print(f"[OK] Created launcher: {studio_sh.name}")


def clone_external_runtime(comfy_dir: Path, repos: list[dict[str, Any]], include_research: bool) -> None:
    if not shutil.which("git"):
        print("[ERROR] git is required to clone external ComfyUI and custom nodes.", file=sys.stderr)
        return
    if not comfy_dir.exists():
        print(f"[CLONE] ComfyUI (GPL-3.0) -> {comfy_dir}")
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/comfyanonymous/ComfyUI.git", str(comfy_dir)], check=True)
    nodes_dir = comfy_dir / "custom_nodes"
    nodes_dir.mkdir(parents=True, exist_ok=True)
    for r in repos:
        if r["name"] in ("ComfyUI", "mcp-for-blender"):
            continue
        if r["name"] == "ComfyUI-HyMotion" and not include_research:
            print(f"[SKIP] {r['name']} skipped on Commercial-Safe track.")
            continue
        target = nodes_dir / r["name"]
        if target.exists():
            print(f"[SKIP] {r['name']} already cloned.")
            continue
        print(f"[CLONE] {r['name']} ({r['license']}) <- {r['url']}")
        subprocess.run(["git", "clone", "--depth", "1", r["url"], str(target)], check=False)


def download_track_models(comfy_dir: Path, track_data: dict[str, Any]) -> None:
    models_root = comfy_dir / "models"
    curl_bin = shutil.which("curl.exe") or shutil.which("curl")
    if not curl_bin:
        print("[WARN] curl not found on PATH; skipping automated model weight download.")
        return
    token = os.environ.get("HF_TOKEN", "").strip()
    for m in track_data.get("models", []):
        for url, rel_target, min_bytes in m.get("files", []):
            dst = models_root / rel_target
            if dst.is_file() and dst.stat().st_size >= min_bytes:
                print(f"[SKIP] {rel_target} already downloaded.")
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            part = dst.with_suffix(dst.suffix + ".part")
            print(f"[DL]   {rel_target} ({m['license']}) <- {url}")
            cmd = [curl_bin, "-fL", "-C", "-", "--retry", "5", "--progress-bar", "-o", str(part)]
            if token:
                cmd.extend(["-H", f"Authorization: Bearer {token}"])
            cmd.append(url)
            res = subprocess.run(cmd)
            if res.returncode == 0 and part.is_file():
                part.replace(dst)
                print(f"[OK]   {rel_target}")
            else:
                print(f"[WARN] Could not finish {rel_target}; re-run installer to resume.")


def main() -> int:
    ap = argparse.ArgumentParser(description="Avatar Anything Hardware-Aware Installer")
    ap.add_argument("--profile", default=None, help="GPU profile id (dual_48gb, single_24gb, single_16gb, single_12gb, single_8gb, apple_or_remote)")
    ap.add_argument("--track", choices=["commercial_safe", "full_research"], default=None, help="Model license compliance track")
    ap.add_argument("--comfy-dir", default=None, help="Path to existing or new external ComfyUI directory")
    ap.add_argument("--remote-comfy-url", default=None, help="Optional remote ComfyUI API URL (e.g. http://192.168.1.50:8189)")
    ap.add_argument("--install-runtime", action="store_true", help="Automatically clone external ComfyUI & custom nodes")
    ap.add_argument("--download-models", action="store_true", help="Automatically download selected model weights")
    ap.add_argument("--non-interactive", action="store_true", help="Accept recommended defaults without prompting")
    args = ap.parse_args()

    data = load_profiles()
    profiles = data["gpu_profiles"]
    tracks = data["license_tracks"]

    print("=" * 72)
    print("  AVATAR ANYTHING  —  Local AI 3D Character Pipeline Setup")
    print("  Flow License: Apache-2.0 | External Models Downloaded Separately")
    print("=" * 72)

    gpus = detect_nvidia_gpus()
    blender_exe = detect_blender()
    rec_profile_id = recommend_profile(gpus)

    print(f"\n[System] OS: {platform.system()} {platform.release()} ({platform.machine()})")
    if gpus:
        for g in gpus:
            print(f"[GPU {g['index']}]  {g['name']} — {g['vram_gb']} GB VRAM")
    else:
        print("[GPU]    No NVIDIA CUDA GPU detected (Apple Silicon / AMD / Remote GPU mode available)")
    print(f"[Blender] {blender_exe or 'Not found on PATH (install Blender 4.2 LTS for Stage 05b/09)'}")

    # 1. Pick GPU profile
    if args.profile:
        chosen_profile_id = args.profile
    elif args.non_interactive:
        chosen_profile_id = rec_profile_id
    else:
        opts = [(p["id"], f"{p['name']}\n      e.g. {p['examples']} | {p['approx_time_per_char_min']}") for p in profiles]
        def_idx = next((i for i, p in enumerate(profiles) if p["id"] == rec_profile_id), 0)
        chosen_profile_id = prompt_choice("Step 1/3 — Select your GPU / Hardware Profile:", opts, def_idx)

    profile = next((p for p in profiles if p["id"] == chosen_profile_id), profiles[2])
    print(f"\n[Selected Profile] {profile['name']}")
    print(f"  Stages enabled   : {', '.join(profile['enabled_stages'])}")
    print(f"  Direct3D quality : {profile['d3d_quality']} | Texture: {profile['texture_resolution']}px | Workers: {profile['workers']}")

    # 2. Pick License Compliance Track
    if args.track:
        chosen_track_id = args.track
    elif args.non_interactive:
        chosen_track_id = "commercial_safe"
    else:
        t_opts = [
            ("commercial_safe", f"{tracks['commercial_safe']['name']}\n      Safe for commercial games/products & EU/UK/KR users."),
            ("full_research", f"{tracks['full_research']['name']}\n      Personal/research only (includes Non-Commercial & EU/UK/KR-excluded weights)."),
        ]
        chosen_track_id = prompt_choice("Step 2/3 — Select Model License Track:", t_opts, 0)

    track = tracks[chosen_track_id]
    print(f"\n[Selected Track] {track['name']}")
    print(f"  {track['summary']}")

    # 3. External ComfyUI runtime location
    default_comfy = Path(args.comfy_dir) if args.comfy_dir else (REPO_ROOT / "third_party_runtime" / "ComfyUI")
    comfy_dir = default_comfy
    remote_url = args.remote_comfy_url or "http://127.0.0.1:8189"
    if not args.non_interactive and not args.comfy_dir:
        raw_dir = input(f"\nStep 3/3 — External ComfyUI directory (Enter = {default_comfy}): ").strip()
        if raw_dir:
            comfy_dir = Path(raw_dir).expanduser().resolve()
        if chosen_profile_id == "apple_or_remote":
            raw_url = input(f"Remote or local ComfyUI URL (Enter = {remote_url}): ").strip()
            if raw_url:
                remote_url = raw_url.rstrip("/")

    # Determine ComfyUI python path
    comfy_py = comfy_dir / ("venv/Scripts/python.exe" if sys.platform == "win32" else "venv/bin/python")
    if not comfy_py.is_file():
        comfy_py = Path(sys.executable)

    # Write portable pipeline_config.json
    is_win = sys.platform == "win32"
    cfg = {
        "schema_version": "1.0",
        "work_dir": str(REPO_ROOT),
        "profile_id": profile["id"],
        "license_track": chosen_track_id,
        "hardware": {
            "gpus": gpus or [{"index": 0, "name": profile["name"], "vram_gb": profile["min_vram_gb"]}],
            "total_vram_gb": sum(g["vram_gb"] for g in gpus) if gpus else profile["min_vram_gb"],
            "per_gpu_vram_gb": max((g["vram_gb"] for g in gpus), default=profile["min_vram_gb"]),
            "preferred_precision": "INT8 / FP8 / Q4_0 GGUF",
            "max_concurrent_heavy_gpu_jobs": profile["max_concurrent_jobs"],
            "default_d3d_quality": profile["d3d_quality"],
            "default_texture_size": profile["texture_resolution"],
            "enabled_stages": profile["enabled_stages"],
        },
        "cache_env": {
            "HF_HOME": str(REPO_ROOT / "cache" / "hf"),
            "HUGGINGFACE_HUB_CACHE": str(REPO_ROOT / "cache" / "hf" / "hub"),
            "TORCH_HOME": str(REPO_ROOT / "cache" / "torch"),
            "TMP": str(REPO_ROOT / "cache" / "tmp"),
            "TEMP": str(REPO_ROOT / "cache" / "tmp"),
        },
        "comfyui": {
            "dir": str(comfy_dir),
            "python": str(comfy_py),
            "launcher": str(REPO_ROOT / ("start_comfyui_gpu0.bat" if is_win else "start_comfyui_gpu0.sh")),
            "host": "127.0.0.1",
            "port": 8189,
            "gpu_index": 0,
            "url": remote_url,
            "gpu1_port": 8190,
            "gpu1_index": 1,
            "gpu1_url": "http://127.0.0.1:8190",
            "gpu1_launcher": str(REPO_ROOT / ("start_comfyui_gpu1.bat" if is_win else "start_comfyui_gpu1.sh")),
            "max_upload_size_mb": 2048,
            "models_dir": str(comfy_dir / "models"),
            "custom_nodes_dir": str(comfy_dir / "custom_nodes"),
            "workflows_api_dir": str(REPO_ROOT / "workflows_api"),
        },
        "blender": {
            "version": "4.2 LTS",
            "executable": blender_exe or "blender",
            "mcp_host": "localhost",
            "mcp_port": 9876,
        },
        "lato2": {
            "cli_wrapper": str(REPO_ROOT / "scripts" / "lato2_retopo.py"),
            "comfyui_node_dir": str(comfy_dir / "custom_nodes" / "ComfyUI-LATO2"),
            "python": str(comfy_dir / "custom_nodes" / "ComfyUI-LATO2" / "envs" / "lato2" / ("Scripts/python.exe" if is_win else "bin/python")),
        },
        "workflows_api": {
            "01_qwen_concept": "workflows_api/01_qwen_concept.json",
            "02_qwen_turnaround": "workflows_api/02_qwen_turnaround.json",
            "02b_qwen_head_upscale": "workflows_api/02b_qwen_head_upscale.json",
            "03_vecshape_coarse": "workflows_api/03_vecshape_coarse.json",
            "04_direct3d_v3_multiview": "workflows_api/04_direct3d_v3_multiview.json",
            "05_watertight_lodtailor": "workflows_api/05_watertight_lodtailor.json",
            "05b_lato2_retopo": "workflows_api/05b_lato2_retopo.json",
            "06_ultratex_flux2_klein": "workflows_api/06_ultratex_flux2_klein.json",
            "07_skintokens_rig": "workflows_api/07_skintokens_rig.json",
            "08_hymotion_anim": "workflows_api/08_hymotion_anim.json",
        },
    }
    CONFIG_OUT.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    print(f"\n[OK] Wrote {CONFIG_OUT}")

    write_launchers(comfy_dir, profile, comfy_py)

    # Optional separate download of external third-party repos & models (with explicit license disclosure)
    want_runtime = args.install_runtime
    want_models = args.download_models
    if not args.non_interactive and not want_runtime:
        print("\n--- External Third-Party Runtime Disclosure ---")
        print("Avatar Anything does NOT bundle ComfyUI, custom nodes, or AI model weights.")
        print("They are downloaded directly from their upstream repositories under their own licenses")
        print("(GPL-3.0, Apache-2.0, MIT, etc. — see THIRD_PARTY_LICENSES.md).")
        want_runtime = prompt_yes_no("Clone external ComfyUI + compatible custom nodes now?", default=False)
    if want_runtime:
        clone_external_runtime(comfy_dir, data["external_repos"], include_research=(chosen_track_id == "full_research"))

    if not args.non_interactive and not want_models and want_runtime:
        want_models = prompt_yes_no(f"Download core model weights for track '{chosen_track_id}' now?", default=False)
    if want_models:
        download_track_models(comfy_dir, track)

    print("\n" + "=" * 72)
    print("  Setup Complete!")
    print(f"  Start Studio UI : {'start_avatar_anything.bat' if is_win else './start_avatar_anything.sh'}")
    print("  Studio URL      : http://127.0.0.1:8765")
    print("  MCP Endpoint    : http://127.0.0.1:8765/mcp")
    print("  Reconfigure GPU : python installer/setup_avatar_anything.py")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
