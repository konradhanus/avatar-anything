"""Localhost Live 3D Character Pipeline Studio & Runner Server.

Runs on http://127.0.0.1:8765 (configurable via --port).
Orchestrates the local 3D AI stack step-by-step:
  01 Concept (Qwen Image 2.1)
  02 Turnaround (Qwen Image Edit 2511 + Multiple-Angles LoRA)
  03 Coarse 3D (VecShape INT8)
  04 Detail Refine (Direct3D-V3 Multiview 1536)
  05 Cleanup (WTiVo + LODTailor)
  05b Retopo (LATO.2 AI Retopology)
  06 Texturing (UltraTex + FLUX.2 Klein 9B)
  07 Rigging (SkinTokens INT8)
  08 Animation (HY-Motion 1.0)
  09 Export (Blender 4.2 -> glTF + FBX)

Streams live progress, ComfyUI WebSocket sampling steps, logs, and generated
artifacts (2D images + interactive 3D GLB/FBX) to the browser via SSE.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import aiohttp
from aiohttp import web

ROOT = Path(os.environ.get("AVATAR_ANYTHING_ROOT", Path(__file__).resolve().parent.parent))
CONFIG_PATH = ROOT / "pipeline_config.json"
RUNS_DIR = ROOT / "runs"
WORKFLOWS_DIR = ROOT / "workflows_api"
STATIC_DIR = ROOT / "runner" / "static"
THREE_LIB_DIR = Path(os.environ.get("COMFYUI_DIR", str(ROOT / "third_party_runtime" / "ComfyUI"))) / "custom_nodes" / "ComfyUI-HyMotion" / "web" / "lib" / "three"

STAGES = [
    {"id": "01_concept", "num": "01", "name": "Concept Art", "tool": "Qwen Image 2.1", "kind": "image"},
    {"id": "02_turnaround", "num": "02", "name": "Turnaround Views", "tool": "Qwen Edit 2511 + Angles LoRA", "kind": "image"},
    {"id": "03_vecshape", "num": "03", "name": "Coarse 3D Mesh", "tool": "VecShape INT8", "kind": "mesh"},
    {"id": "04_direct3d_v3", "num": "04", "name": "High-Poly Refine", "tool": "Direct3D-V3 1536", "kind": "mesh"},
    {"id": "05_cleanup", "num": "05", "name": "Watertight Cleanup", "tool": "WTiVo + LODTailor", "kind": "mesh"},
    {"id": "05b_retopo", "num": "05b", "name": "Character Retopo", "tool": "Face-Priority Retopo / LATO.2", "kind": "mesh"},
    {"id": "06_texture", "num": "06", "name": "PBR Texturing", "tool": "UltraTex + FLUX.2 Klein 9B", "kind": "mesh"},
    {"id": "07_rig", "num": "07", "name": "Auto-Rig & Skin", "tool": "SkinTokens INT8", "kind": "mesh"},
    {"id": "08_anim", "num": "08", "name": "Text-to-Motion", "tool": "HY-Motion 1.0", "kind": "anim"},
    {"id": "09_export", "num": "09", "name": "Game Export", "tool": "Blender 4.2 -> GLB / FBX", "kind": "mesh"},
]


def load_config() -> dict[str, Any]:
    if CONFIG_PATH.is_file():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {
        "comfyui": {
            "dir": str(ROOT / "third_party_runtime" / "ComfyUI"),
            "url": "http://127.0.0.1:8189",
            "port": 8189,
            "launcher": str(ROOT / "start_comfyui_api.bat"),
        },
        "blender": {
            "executable": shutil.which("blender") or "blender",
            "mcp_host": "localhost",
            "mcp_port": 9876,
        },
        "lato2": {
            "cli_wrapper": str(ROOT / "scripts" / "lato2_retopo.py"),
            "python": str(ROOT / "third_party_runtime" / "ComfyUI" / "custom_nodes" / "ComfyUI-LATO2" / "envs" / "lato2" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")),
        },
    }


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip().lower()).strip("_")
    return s[:40] or "character"


def glb_has_uvs(path: Path) -> bool:
    """Fast check (<1ms) whether a GLB embeds TEXCOORD_0 AND a bound material so trimesh loads TextureVisuals."""
    try:
        if path.suffix.lower() != ".glb" or not path.is_file():
            return False
        import struct
        with open(path, "rb") as f:
            hdr = f.read(20)
            if len(hdr) < 20 or hdr[:4] != b"glTF":
                return False
            chunk_len, chunk_type = struct.unpack_from("<II", hdr, 12)
            if chunk_type != 0x4E4F534A or chunk_len <= 0 or chunk_len > 32_000_000:
                return False
            doc = json.loads(f.read(chunk_len).decode("utf-8", errors="ignore"))
        if not doc.get("materials"):
            return False
        for m in doc.get("meshes", []):
            for prim in m.get("primitives", []):
                if "TEXCOORD_0" in (prim.get("attributes") or {}) and prim.get("material") is not None:
                    return True
    except Exception:
        return False
    return False


def normalize_pose_mode(val: Any) -> str:
    s = str(val or "").strip().lower()
    if s in ("a_pose", "a_pose_wide", "apose"):
        return "a_pose_wide"
    if s in ("creature", "creature_neutral", "animal", "neutral"):
        return "creature_neutral"
    return "t_pose"


def normalize_anim_motions(
    raw_motions: Any,
    fallback_prompt: str = "A game character walks forward calmly and stops.",
) -> list[dict[str, Any]]:
    """Normalize a list of motion definitions [{name, prompt, duration}] with legacy fallback."""
    out: list[dict[str, Any]] = []
    if isinstance(raw_motions, list):
        for idx, item in enumerate(raw_motions):
            if isinstance(item, str):
                prompt_txt = item.strip()
                name_txt = f"motion_{idx + 1:02d}"
                dur_val = 3.0
            elif isinstance(item, dict):
                prompt_txt = str(item.get("prompt") or "").strip()
                name_txt = str(item.get("name") or "").strip() or f"motion_{idx + 1:02d}"
                try:
                    dur_val = float(item.get("duration") or 3.0)
                except (TypeError, ValueError):
                    dur_val = 3.0
            else:
                continue
            if not prompt_txt:
                continue
            dur_val = round(max(1.0, min(10.0, dur_val)), 1)
            out.append({"name": name_txt[:32], "prompt": prompt_txt, "duration": dur_val})
    if not out:
        fb = (fallback_prompt or "A game character walks forward calmly and stops.").strip()
        out.append({"name": "motion_01", "prompt": fb, "duration": 3.0})
    return out


def port_open(host: str, port: int, timeout: float = 0.5) -> bool:
    check_host = "127.0.0.1" if host in ("localhost", "") else host
    try:
        with socket.create_connection((check_host, port), timeout=timeout):
            return True
    except OSError:
        return False


def get_free_commit_gb() -> float:
    """Return available Windows virtual commit memory (RAM + Pagefile) in GB."""
    if sys.platform != "win32":
        return 64.0
    try:
        import ctypes

        class _MEM(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        m = _MEM(dwLength=ctypes.sizeof(_MEM))
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return float(m.ullAvailPageFile) / (1024 ** 3)
    except Exception:
        pass
    return 64.0


def get_gpu_telemetry() -> list[dict[str, Any]]:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=index,name,memory.used,memory.total,utilization.gpu,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
        gpus = []
        for line in out.strip().splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 6:
                gpus.append({
                    "index": int(parts[0]),
                    "name": parts[1],
                    "vram_used_mb": int(parts[2]),
                    "vram_total_mb": int(parts[3]),
                    "util_pct": int(parts[4]),
                    "temp_c": int(parts[5]),
                })
        return gpus
    except Exception:
        return []


class PipelineManager:
    def __init__(self) -> None:
        self.cfg = load_config()
        self.comfy_url: str = self.cfg["comfyui"]["url"].rstrip("/")
        self.comfy_dir = Path(self.cfg["comfyui"]["dir"])
        self.comfy_input_dir = self.comfy_dir / "input"
        self.comfy_output_dir = self.comfy_dir / "output"
        c_cfg = self.cfg["comfyui"]
        self.comfy_workers: dict[int, dict[str, Any]] = {
            0: {
                "gpu": 0,
                "url": c_cfg["url"].rstrip("/"),
                "port": int(c_cfg.get("port", 8189)),
                "launcher": Path(c_cfg["launcher"]),
                "proc": None,
                "stages_run": set(),
                "last_stage": None,
                "lock": asyncio.Lock(),
                "busy_run_id": None,
                "busy_stage_id": None,
            },
            1: {
                "gpu": 1,
                "url": c_cfg.get("gpu1_url", "http://127.0.0.1:8190").rstrip("/"),
                "port": int(c_cfg.get("gpu1_port", 8190)),
                "launcher": Path(c_cfg.get("gpu1_launcher", str(ROOT / "start_comfyui_gpu1.bat"))),
                "proc": None,
                "stages_run": set(),
                "last_stage": None,
                "lock": asyncio.Lock(),
                "busy_run_id": None,
                "busy_stage_id": None,
            },
        }
        self.host = "127.0.0.1"
        self.port = 8765
        self.subscribers: set[asyncio.Queue] = set()
        self.active_tasks: dict[str, asyncio.Task] = {}
        self.active_states: dict[str, dict[str, Any]] = {}
        self.cancel_flags: set[str] = set()
        self.run_gpu_slot: dict[str, int] = {}
        self.last_ai_event: dict[str, Any] | None = None
        self._nodes_cache: tuple[float, set[str]] = (0.0, set())
        self._preview_lock = asyncio.Lock()
        self._queue_lock = asyncio.Lock()
        self.queue_path = RUNS_DIR / "_batch_queue.json"
        self.batch_queue: list[str] = []
        self.queue_paused: bool = False
        self.folders_path = RUNS_DIR / "_folders.json"
        self.folders: list[dict[str, Any]] = []
        self.folder_assignments: dict[str, str] = {}
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        self._recover_stale_runs()
        self._load_queue()
        self._load_folders()

    @property
    def active_run_id(self) -> str | None:
        self._prune_tasks()
        return next(iter(self.active_tasks.keys()), None)

    def _prune_tasks(self) -> None:
        done_ids = [rid for rid, t in self.active_tasks.items() if t.done()]
        for rid in done_ids:
            self.active_tasks.pop(rid, None)
            self.active_states.pop(rid, None)
            self.run_gpu_slot.pop(rid, None)
            self.cancel_flags.discard(rid)

    def is_cancelled(self, run_id: str | None) -> bool:
        return bool(run_id and run_id in self.cancel_flags)

    def _worker(self, gpu: int = 0) -> dict[str, Any]:
        return self.comfy_workers[1 if gpu == 1 else 0]

    def _load_queue(self) -> None:
        self.batch_queue = []
        self.queue_paused = False
        if not self.queue_path.is_file():
            return
        try:
            data = json.loads(self.queue_path.read_text(encoding="utf-8"))
            self.queue_paused = bool(data.get("paused", False))
            raw_items = data.get("items") or []
            seen: set[str] = set()
            for rid in raw_items:
                if not isinstance(rid, str) or rid in seen:
                    continue
                st = self.load_run(rid)
                if st and st.get("status") == "queued":
                    self.batch_queue.append(rid)
                    seen.add(rid)
        except Exception:
            self.batch_queue = []

    def _save_queue(self) -> None:
        payload = json.dumps(
            {"paused": self.queue_paused, "items": list(self.batch_queue), "updated_at": time.time()},
            indent=2,
        ) + "\n"
        tmp = self.queue_path.with_name(f"._batch_queue_{uuid.uuid4().hex[:8]}.tmp")
        try:
            tmp.write_text(payload, encoding="utf-8")
            os.replace(tmp, self.queue_path)
        except Exception:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
            self.queue_path.write_text(payload, encoding="utf-8")
        self.broadcast("queue_update", self.queue_summary())

    def queue_summary(self) -> dict[str, Any]:
        self._prune_tasks()
        live_ids: list[str] = []
        names: list[str] = []
        for rid in self.batch_queue:
            st = self.load_run(rid)
            if st and st.get("status") == "queued":
                live_ids.append(rid)
                names.append(st.get("name") or rid)
        if len(live_ids) != len(self.batch_queue):
            self.batch_queue = live_ids
        return {
            "paused": self.queue_paused,
            "active_run_id": self.active_run_id,
            "queued_ids": live_ids,
            "queued_names": names,
            "queued_count": len(live_ids),
            "next_name": names[0] if names else None,
        }

    async def enqueue_batch(self, specs: list[dict[str, Any]], start_now: bool = True) -> list[dict[str, Any]]:
        all_stage_ids = [s["id"] for s in STAGES]
        created_runs: list[dict[str, Any]] = []
        base_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_epoch = time.time()
        async with self._queue_lock:
            for idx, body in enumerate(specs):
                prompt = str(body.get("prompt") or "").strip()
                if not prompt:
                    continue
                name = str(body.get("name") or "").strip() or slugify(prompt[:24])
                anim_prompt = str(body.get("anim_prompt") or "A game character walks forward calmly and stops.").strip()
                anim_motions = normalize_anim_motions(body.get("anim_motions"), anim_prompt)
                retopo_mode = str(body.get("retopo_mode") or "face_adaptive").strip().lower()
                if retopo_mode not in ("face_adaptive", "lato2"):
                    retopo_mode = "face_adaptive"
                pose_mode = normalize_pose_mode(body.get("pose_mode"))
                d3d_quality = "1024" if str(body.get("d3d_quality") or "1536").strip() == "1024" else "1536"
                vert_num = max(200, min(30000, int(body.get("vert_num") or 10000)))
                seed = int(body.get("seed") or (42000 + idx * 137))
                raw_stages = body.get("stages") or all_stage_ids
                ordered = [sid for sid in all_stage_ids if sid in raw_stages]
                if not ordered:
                    ordered = list(all_stage_ids)
                step_by_step = bool(body.get("step_by_step", False))
                custom_id = f"{base_ts}_{idx + 1:02d}_{slugify(name)[:28]}"
                st = self.create_run(
                    name=name,
                    prompt=prompt,
                    anim_prompt=anim_motions[0]["prompt"],
                    vert_num=vert_num,
                    seed=seed,
                    selected_stages=ordered,
                    step_by_step=step_by_step,
                    retopo_mode=retopo_mode,
                    anim_motions=anim_motions,
                    pose_mode=pose_mode,
                    d3d_quality=d3d_quality,
                    run_id_override=custom_id,
                    created_at_override=base_epoch + idx * 0.01,
                )
                self.batch_queue.append(st["id"])
                created_runs.append(st)
            if start_now:
                self.queue_paused = False
            self._save_queue()
        if start_now and created_runs:
            asyncio.create_task(self.pump_queue(delay_s=0.25))
        return created_runs

    async def pump_queue(self, delay_s: float = 0.0) -> str | None:
        if delay_s > 0:
            await asyncio.sleep(delay_s)
        async with self._queue_lock:
            if self.queue_paused:
                return None
            self._prune_tasks()
            # Strictly sequential one-by-one execution so each unit gets FULL Dual-GPU speed & clean VRAM
            if len(self.active_tasks) > 0:
                return None
            next_state: dict[str, Any] | None = None
            while self.batch_queue:
                cand_id = self.batch_queue.pop(0)
                st = self.load_run(cand_id)
                if not st or st.get("status") != "queued":
                    continue
                pending = [
                    sid for sid in (st.get("pending_stages") or [])
                    if st["stages"].get(sid, {}).get("enabled", True)
                    and st["stages"].get(sid, {}).get("status") not in ("done", "skipped")
                ]
                if not pending:
                    continue
                next_state = st
                break
            self._save_queue()
            if next_state is None:
                return None
            next_id = next_state["id"]
            pending = [
                sid for sid in (next_state.get("pending_stages") or [])
                if next_state["stages"].get(sid, {}).get("enabled", True)
                and next_state["stages"].get(sid, {}).get("status") not in ("done", "skipped")
            ]
            # Reclaim Windows Virtual Commit cleanly between queued units (PyTorch/llama.cpp mmap holds Commit until process exit)
            low_commit = get_free_commit_gb() < 34.0
            for g in (0, 1):
                try:
                    alive_g, _ = await self.comfy_alive(g)
                    if alive_g and not self._worker(g)["lock"].locked():
                        if low_commit:
                            await asyncio.to_thread(self._kill_comfyui_on_port, g)
                            await asyncio.sleep(0.8)
                            await self.start_comfyui(g)
                        else:
                            await self.free_comfy_vram(next_state, "queue", gpu=g)
                except Exception:
                    pass
            rem = len(self.batch_queue)
            self.log(next_state, "queue", f"[Batch Queue] Auto-starting '{next_state['name']}' ({rem} more queued after this)")
            self.active_tasks[next_id] = asyncio.create_task(
                self.run_pipeline(
                    next_id,
                    pending,
                    step_by_step=bool(next_state.get("step_by_step", False)),
                    gpu_slot=0,
                )
            )
            self._save_queue()
            return next_id

    async def clear_queue(self) -> int:
        cleared = 0
        async with self._queue_lock:
            for rid in list(self.batch_queue):
                st = self.load_run(rid)
                if st and st.get("status") == "queued":
                    st["status"] = "cancelled"
                    self.save_run(st)
                    cleared += 1
            self.batch_queue = []
            self._save_queue()
        return cleared

    def _recover_stale_runs(self) -> None:
        all_ids = [s["id"] for s in STAGES]
        for d in RUNS_DIR.iterdir():
            sp = d / "run_state.json"
            if not sp.is_file():
                continue
            try:
                st = json.loads(sp.read_text(encoding="utf-8"))
                changed = False
                if st.get("status") == "running":
                    st["status"] = "waiting_approval"
                    changed = True
                for sid, sinfo in st.get("stages", {}).items():
                    if sinfo.get("status") == "running":
                        sinfo["status"] = "pending"
                        sinfo["detail"] = "Przerwano restartem serwera — gotowy do wznowienia"
                        changed = True
                # Prune already-completed stages from pending_stages so Approve/Continue never re-runs finished stages
                stages_map = st.get("stages", {})
                if st.get("status") == "waiting_approval":
                    old_pending = list(st.get("pending_stages") or [])
                    new_pending = [
                        sid for sid in all_ids
                        if stages_map.get(sid, {}).get("enabled", True)
                        and stages_map.get(sid, {}).get("status") not in ("done", "skipped")
                    ]
                    if old_pending != new_pending:
                        st["pending_stages"] = new_pending
                        changed = True
                    if not st.get("waiting_stage_id"):
                        done_ids = [sid for sid in all_ids if stages_map.get(sid, {}).get("status") == "done"]
                        if done_ids:
                            st["waiting_stage_id"] = done_ids[-1]
                            changed = True
                if changed:
                    sp.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")
            except Exception:
                pass

    def _send_blender_mcp_code(self, code: str) -> dict[str, Any]:
        raw_host = self.cfg["blender"].get("mcp_host", "127.0.0.1")
        host = "127.0.0.1" if raw_host in ("localhost", "") else raw_host
        port = int(self.cfg["blender"].get("mcp_port", 9876))
        payload = json.dumps({"type": "execute_code", "params": {"code": code}}).encode("utf-8")
        with socket.create_connection((host, port), timeout=15) as sock:
            sock.settimeout(60)
            sock.sendall(payload)
            chunks = []
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
                try:
                    return json.loads(b"".join(chunks).decode("utf-8"))
                except json.JSONDecodeError:
                    continue
        raise RuntimeError("Empty or invalid response from Blender MCP socket")

    def _focus_blender_window(self) -> bool:
        """Bring an open Blender window to the foreground on Windows so the user sees it immediately."""
        if sys.platform != "win32":
            return False
        try:
            import ctypes
            user32 = ctypes.windll.user32
            found_hwnd = []

            @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            def enum_cb(hwnd, _lparam):
                if user32.IsWindowVisible(hwnd):
                    length = user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buf = ctypes.create_unicode_buffer(length + 1)
                        user32.GetWindowTextW(hwnd, buf, length + 1)
                        title = buf.value
                        if "Blender" in title and "Visual Studio" not in title and "Antigravity" not in title:
                            found_hwnd.append(hwnd)
                            return False
                return True

            user32.EnumWindows(enum_cb, 0)
            if found_hwnd:
                hwnd = found_hwnd[0]
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                else:
                    user32.ShowWindow(hwnd, 5)  # SW_SHOW
                # Allow foreground focus reliably on Windows
                user32.keybd_event(0x12, 0, 0, 0)  # Alt press
                user32.keybd_event(0x12, 0, 2, 0)  # Alt release
                user32.SetForegroundWindow(hwnd)
                return True
        except Exception:
            pass
        return False

    def _build_blender_import_script(self, target: Path) -> str:
        ext = target.suffix.lower()
        p_str = str(target).replace("\\", "/")
        if ext == ".blend":
            return (
                "import bpy\n"
                f"bpy.ops.wm.open_mainfile(filepath={p_str!r})\n"
                "for win in bpy.context.window_manager.windows:\n"
                "    for area in win.screen.areas:\n"
                "        if area.type == 'VIEW_3D':\n"
                "            for space in area.spaces:\n"
                "                if space.type == 'VIEW_3D':\n"
                "                    space.shading.type = 'MATERIAL'\n"
                "print('OPENED_BLEND:', bpy.data.filepath)\n"
            )
        if ext in (".glb", ".gltf"):
            imp = f"bpy.ops.import_scene.gltf(filepath={p_str!r})"
        elif ext == ".fbx":
            imp = f"bpy.ops.import_scene.fbx(filepath={p_str!r})"
        elif ext == ".obj":
            imp = f"bpy.ops.wm.obj_import(filepath={p_str!r})"
        else:
            raise ValueError(f"Unsupported 3D format for Blender import: {ext}")

        return (
            "import bpy\n"
            "if bpy.context.object and bpy.context.object.mode != 'OBJECT':\n"
            "    try: bpy.ops.object.mode_set(mode='OBJECT')\n"
            "    except Exception: pass\n"
            "# Clear scene objects safely while preserving user preferences & MCP connection\n"
            "for obj in list(bpy.data.objects):\n"
            "    bpy.data.objects.remove(obj, do_unlink=True)\n"
            "for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions, bpy.data.materials, bpy.data.images):\n"
            "    for datablock in list(coll):\n"
            "        if datablock.users == 0:\n"
            "            coll.remove(datablock)\n"
            f"{imp}\n"
            "imported = [o for o in bpy.context.scene.objects if o.type in ('MESH', 'ARMATURE')]\n"
            "bpy.ops.object.select_all(action='DESELECT')\n"
            "for o in imported:\n"
            "    o.select_set(True)\n"
            "if imported:\n"
            "    bpy.context.view_layer.objects.active = imported[0]\n"
            "# Switch 3D Viewport to Material Preview & frame imported character\n"
            "for win in bpy.context.window_manager.windows:\n"
            "    for area in win.screen.areas:\n"
            "        if area.type == 'VIEW_3D':\n"
            "            for space in area.spaces:\n"
            "                if space.type == 'VIEW_3D':\n"
            "                    space.shading.type = 'MATERIAL'\n"
            "            reg = next((r for r in area.regions if r.type == 'WINDOW'), None)\n"
            "            if reg and imported:\n"
            "                try:\n"
            "                    with bpy.context.temp_override(window=win, area=area, region=reg):\n"
            "                        bpy.ops.view3d.view_selected()\n"
            "                except Exception:\n"
            "                    pass\n"
            "# Configure timeline if imported model has animations\n"
            "arms = [o for o in imported if o.type == 'ARMATURE' and o.animation_data and o.animation_data.action]\n"
            "if arms:\n"
            "    act = arms[0].animation_data.action\n"
            "    bpy.context.scene.frame_start = max(1, int(round(act.frame_range[0])))\n"
            "    bpy.context.scene.frame_end = max(2, int(round(act.frame_range[1])))\n"
            "    bpy.context.scene.frame_set(bpy.context.scene.frame_start)\n"
            "print('IMPORTED_STAGE_MESH:', [o.name for o in imported])\n"
        )

    def send_artifact_to_blender(self, run_id: str, stage_id: str, rel_path: str | None = None) -> dict[str, Any]:
        state = self.load_run(run_id)
        if not state:
            raise FileNotFoundError("Run not found")
        run_dir = self._run_dir(run_id)
        target: Path | None = None
        if rel_path:
            cand = (run_dir / rel_path).resolve()
            if cand.is_file() and cand.suffix.lower() in (".glb", ".gltf", ".fbx", ".obj", ".blend"):
                target = cand
        if target is None:
            target = self._find_latest_mesh(state, [stage_id])
        if target is None:
            # Also allow opening .blend if stage only has .blend
            for a in reversed(state["stages"].get(stage_id, {}).get("artifacts", [])):
                p = run_dir / a["rel_path"]
                if p.is_file() and p.suffix.lower() in (".glb", ".gltf", ".fbx", ".obj", ".blend"):
                    target = p
                    break
        if target is None:
            raise FileNotFoundError(f"Brak pliku 3D do otwarcia w etapie {stage_id}")

        raw_host = self.cfg["blender"].get("mcp_host", "127.0.0.1")
        port = int(self.cfg["blender"].get("mcp_port", 9876))
        mcp_online = port_open(raw_host, port, timeout=0.5)

        if mcp_online:
            code = self._build_blender_import_script(target)
            res = self._send_blender_mcp_code(code)
            if isinstance(res, dict) and res.get("status") == "error":
                raise RuntimeError(res.get("message") or f"Blender MCP error: {res}")
            focused = self._focus_blender_window()
            self.log(state, stage_id, f"Opened {target.name} in Blender MCP (localhost:{port})")
            self.save_run(state)
            return {
                "status": "ok",
                "mode": "mcp",
                "file": str(target),
                "filename": target.name,
                "focused": focused,
                "blender_response": res,
            }

        # Fallback: Blender MCP is offline -> launch Blender directly with this model loaded & framed!
        exe = Path(self.cfg["blender"]["executable"])
        if not exe.is_file():
            raise FileNotFoundError(f"Blender executable not found: {exe}")
        if target.suffix.lower() == ".blend":
            cmd = [str(exe), str(target)]
        else:
            helper_py = ROOT / "runner" / "_open_in_blender.py"
            helper_py.write_text(self._build_blender_import_script(target), encoding="utf-8")
            cmd = [str(exe), "--python", str(helper_py)]
        proc = subprocess.Popen(
            cmd,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS,
            close_fds=True,
        )
        self.log(state, stage_id, f"Launched Blender 4.2 directly with {target.name} (pid={proc.pid})")
        self.save_run(state)
        return {
            "status": "ok",
            "mode": "launched_blender",
            "pid": proc.pid,
            "file": str(target),
            "filename": target.name,
        }

    def pull_from_blender_to_stage(self, run_id: str, stage_id: str) -> dict[str, Any]:
        state = self.load_run(run_id)
        if not state:
            raise FileNotFoundError("Run not found")
        raw_host = self.cfg["blender"].get("mcp_host", "127.0.0.1")
        port = int(self.cfg["blender"].get("mcp_port", 9876))
        if not port_open(raw_host, port, timeout=0.5):
            raise RuntimeError(
                f"Blender MCP nie jest podlaczony na porcie {port}. "
                "W otwartym Blenderze wcisnij N -> zakladka 'MCP for Blender' -> kliknij 'Connect to Claude / Start Server', a potem sprobuj ponownie."
            )
        stage_dir = self._run_dir(run_id) / stage_id
        stage_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%H%M%S")
        out_path = stage_dir / f"{state['slug']}_blender_edit_{stamp}.glb"
        p_str = str(out_path).replace("\\", "/")
        code = (
            "import bpy\n"
            "if bpy.context.object and bpy.context.object.mode != 'OBJECT':\n"
            "    try: bpy.ops.object.mode_set(mode='OBJECT')\n"
            "    except Exception: pass\n"
            "def _is_gltf_bone_helper(o):\n"
            "    if o.type != 'MESH': return False\n"
            "    colls = [c.name for c in getattr(o, 'users_collection', [])]\n"
            "    if any('glTF_not_exported' in c for c in colls): return True\n"
            "    if o.name.startswith('Icosphere') and not o.vertex_groups and o.parent is None: return True\n"
            "    return False\n"
            "targets = [o for o in bpy.context.scene.objects if o.type in ('MESH', 'ARMATURE') and not _is_gltf_bone_helper(o)]\n"
            "if not targets:\n"
            "    raise RuntimeError('Brak obiektow MESH lub ARMATURE na scenie w Blenderze!')\n"
            "bpy.ops.object.select_all(action='DESELECT')\n"
            "for o in targets:\n"
            "    o.select_set(True)\n"
            "bpy.context.view_layer.objects.active = targets[0]\n"
            f"bpy.ops.export_scene.gltf(filepath={p_str!r}, use_selection=True, export_format='GLB', "
            "export_texcoords=True, export_normals=True, export_materials='EXPORT', "
            "export_skins=True, export_animations=True, export_animation_mode='ACTIONS')\n"
            f"print('EXPORTED_MCP_EDIT:', {p_str!r}, [o.name for o in targets])\n"
        )
        res = self._send_blender_mcp_code(code)
        if isinstance(res, dict) and res.get("status") == "error":
            raise RuntimeError(res.get("message") or f"Blender MCP export error: {res}")
        if not out_path.is_file():
            raise RuntimeError(f"Blender MCP did not write {out_path}: {res}")
        art = self.add_artifact(state, stage_id, out_path, f"Blender edit ({stamp})")
        self.log(state, stage_id, f"Pulled edited mesh from Blender MCP -> {out_path.name}")
        return {"status": "ok", "artifact": art, "blender_response": res}

    def broadcast(self, event: str, payload: dict[str, Any]) -> None:
        msg = json.dumps({"event": event, "data": payload, "ts": time.time()})
        dead = []
        for q in self.subscribers:
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                dead.append(q)
        for q in dead:
            self.subscribers.discard(q)

    def _run_dir(self, run_id: str) -> Path:
        return RUNS_DIR / run_id

    def _state_path(self, run_id: str) -> Path:
        return self._run_dir(run_id) / "run_state.json"

    def _load_folders(self) -> None:
        self.folders = []
        self.folder_assignments = {}
        if not self.folders_path.is_file():
            return
        try:
            data = json.loads(self.folders_path.read_text(encoding="utf-8"))
            seen_ids: set[str] = set()
            for item in data.get("folders") or []:
                if not isinstance(item, dict):
                    continue
                fid = str(item.get("id") or "").strip()
                fname = re.sub(r"\s+", " ", str(item.get("name") or "").strip())[:64]
                if not fid or not fname or fid in seen_ids:
                    continue
                seen_ids.add(fid)
                entry: dict[str, Any] = {
                    "id": fid,
                    "name": fname,
                    "created_at": float(item.get("created_at") or time.time()),
                }
                if item.get("updated_at") is not None:
                    entry["updated_at"] = float(item["updated_at"])
                self.folders.append(entry)
            raw_assign = data.get("assignments") or {}
            if isinstance(raw_assign, dict):
                for rid, fid in raw_assign.items():
                    if isinstance(rid, str) and isinstance(fid, str) and fid in seen_ids:
                        self.folder_assignments[rid] = fid
        except Exception:
            self.folders = []
            self.folder_assignments = {}

    def _save_folders(self) -> None:
        payload = json.dumps(
            {
                "folders": list(self.folders),
                "assignments": dict(self.folder_assignments),
                "updated_at": time.time(),
            },
            indent=2,
            ensure_ascii=False,
        ) + "\n"
        tmp = self.folders_path.with_name(f"._folders_{uuid.uuid4().hex[:8]}.tmp")
        try:
            tmp.write_text(payload, encoding="utf-8")
            os.replace(tmp, self.folders_path)
        except Exception:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
            self.folders_path.write_text(payload, encoding="utf-8")
        self.broadcast("folders_update", self.folders_payload())

    def folders_payload(self) -> dict[str, Any]:
        return {
            "folders": list(self.folders),
            "assignments": dict(self.folder_assignments),
        }

    def create_folder(self, name: str) -> dict[str, Any]:
        clean = re.sub(r"\s+", " ", str(name or "").strip())[:64]
        if not clean:
            raise ValueError("Folder name is required.")
        folder = {
            "id": f"fld_{uuid.uuid4().hex[:8]}",
            "name": clean,
            "created_at": time.time(),
        }
        self.folders.append(folder)
        self._save_folders()
        return folder

    def rename_folder(self, folder_id: str, name: str) -> dict[str, Any]:
        clean = re.sub(r"\s+", " ", str(name or "").strip())[:64]
        if not clean:
            raise ValueError("Folder name is required.")
        for f in self.folders:
            if f["id"] == folder_id:
                f["name"] = clean
                f["updated_at"] = time.time()
                self._save_folders()
                return f
        raise KeyError("Folder not found.")

    def delete_folder(self, folder_id: str) -> dict[str, Any]:
        before = len(self.folders)
        self.folders = [f for f in self.folders if f["id"] != folder_id]
        if len(self.folders) == before:
            raise KeyError("Folder not found.")
        unassigned = [rid for rid, fid in self.folder_assignments.items() if fid == folder_id]
        for rid in unassigned:
            self.folder_assignments.pop(rid, None)
        self._save_folders()
        return {"deleted_id": folder_id, "unassigned_count": len(unassigned)}

    def move_run_to_folder(self, run_id: str, folder_id: str | None) -> dict[str, Any]:
        if not self._state_path(run_id).is_file():
            raise FileNotFoundError("Run not found.")
        target = str(folder_id).strip() if folder_id is not None else ""
        if not target:
            self.folder_assignments.pop(run_id, None)
            self._save_folders()
            return {"run_id": run_id, "folder_id": None}
        if not any(f["id"] == target for f in self.folders):
            raise KeyError("Folder not found.")
        self.folder_assignments[run_id] = target
        self._save_folders()
        return {"run_id": run_id, "folder_id": target}

    def load_run(self, run_id: str) -> dict[str, Any] | None:
        p = self._state_path(run_id)
        if not p.is_file():
            return None
        data = json.loads(p.read_text(encoding="utf-8"))
        data["folder_id"] = self.folder_assignments.get(data.get("id", run_id))
        return data

    def save_run(self, state: dict[str, Any]) -> None:
        p = self._state_path(state["id"])
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(state, indent=2) + "\n"
        tmp = p.with_name(f".run_state_{uuid.uuid4().hex[:8]}.tmp")
        try:
            tmp.write_text(payload, encoding="utf-8")
            os.replace(tmp, p)
        except Exception:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
            p.write_text(payload, encoding="utf-8")
        self.broadcast("run_update", {**state, "folder_id": self.folder_assignments.get(state["id"])})

    def list_runs(self) -> list[dict[str, Any]]:
        runs = []
        if not RUNS_DIR.exists():
            return runs
        for d in sorted(RUNS_DIR.iterdir(), reverse=True):
            if not d.is_dir():
                continue
            sp = d / "run_state.json"
            if sp.is_file():
                try:
                    data = json.loads(sp.read_text(encoding="utf-8"))
                    data["folder_id"] = self.folder_assignments.get(data.get("id", d.name))
                    runs.append(data)
                except Exception:
                    pass
        return runs

    def log(self, state: dict[str, Any], stage_id: str, line: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        entry = f"[{stamp}] [{stage_id}] {line}"
        state.setdefault("logs", []).append(entry)
        if len(state["logs"]) > 500:
            state["logs"] = state["logs"][-500:]
        self.broadcast("log", {"run_id": state["id"], "stage_id": stage_id, "line": entry})

    def set_stage(self, state: dict[str, Any], stage_id: str, **updates: Any) -> None:
        st = state["stages"][stage_id]
        st.update(updates)
        self.save_run(state)

    def add_artifact(self, state: dict[str, Any], stage_id: str, file_path: Path, label: str | None = None) -> dict[str, Any]:
        rel = file_path.relative_to(self._run_dir(state["id"])).as_posix()
        ext = file_path.suffix.lower()
        atype = "image" if ext in (".png", ".jpg", ".jpeg", ".webp") else (
            "model3d" if ext in (".glb", ".gltf", ".fbx", ".obj") else "file"
        )
        art = {
            "label": label or file_path.name,
            "filename": file_path.name,
            "rel_path": rel,
            "url": f"/runs/{state['id']}/{rel}",
            "type": atype,
            "ext": ext,
            "size_kb": round(file_path.stat().st_size / 1024, 1) if file_path.is_file() else 0,
            "created_at": time.time(),
        }
        artifacts = state["stages"][stage_id].setdefault("artifacts", [])
        artifacts[:] = [a for a in artifacts if a["rel_path"] != rel]
        artifacts.append(art)
        state["latest_artifact"] = {"stage_id": stage_id, **art}
        self.save_run(state)
        self.broadcast("artifact", {"run_id": state["id"], "stage_id": stage_id, "artifact": art})
        return art

    async def comfy_alive(self, gpu: int = 0) -> tuple[bool, dict[str, Any]]:
        w = self._worker(gpu)
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=2.5)) as sess:
                async with sess.get(f"{w['url']}/system_stats") as r:
                    if r.status == 200:
                        return True, await r.json()
        except Exception:
            pass
        return False, {}

    async def comfy_registered_nodes(self, gpu: int = 0) -> set[str]:
        now = time.time()
        cached_ts, cached_nodes = self._nodes_cache
        if cached_nodes and (now - cached_ts) < 60.0:
            return cached_nodes
        w = self._worker(gpu)
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4.0)) as sess:
                async with sess.get(f"{w['url']}/object_info") as r:
                    if r.status == 200:
                        data = await r.json()
                        keys = set(data.keys())
                        self._nodes_cache = (now, keys)
                        return keys
        except Exception:
            pass
        return cached_nodes

    def check_stage_readiness(self, comfy_online: bool, registered_nodes: set[str]) -> dict[str, dict[str, Any]]:
        models_dir = Path(self.cfg["comfyui"]["models_dir"])
        d3d_dir = Path(self.cfg["models"]["refine_3d"]["direct3d_v3_dir"])
        lato_py = Path(self.cfg["lato2"]["python"])
        lato_ckpt = Path(self.cfg["lato2"]["ckpt_dir"])
        blender_exe = Path(self.cfg["blender"]["executable"])

        stage_specs: dict[str, dict[str, Any]] = {
            "01_concept": {
                "needs_comfy": True,
                "workflow": "01_qwen_concept.json",
                "nodes": ["UNETLoader", "CLIPLoader", "VAELoader", "KSampler"],
                "files": [
                    ("Qwen 2.1 INT8", models_dir / "diffusion_models/qwen_image_2.1_int8_convrot.safetensors", 1_000_000_000),
                    ("Qwen3-VL 8B", models_dir / "text_encoders/qwen3vl_8b_int8_convrot.safetensors", 1_000_000_000),
                    ("Qwen 2.1 VAE", models_dir / "vae/qwen_image_2.1_vae_bf16.safetensors", 100_000_000),
                ],
            },
            "02_turnaround": {
                "needs_comfy": True,
                "workflow": "02_qwen_turnaround.json",
                "nodes": ["UNETLoader", "LoraLoaderModelOnly", "TextEncodeQwenImageEditPlus"],
                "files": [
                    ("Qwen Edit 2511 INT8", models_dir / "diffusion_models/qwen_image_edit_2511_int8_convrot.safetensors", 18_000_000_000),
                    ("Qwen 2.5 VL 7B FP8", models_dir / "text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors", 8_000_000_000),
                    ("Qwen Image VAE", models_dir / "vae/qwen_image_vae.safetensors", 200_000_000),
                    ("Lightning 4-step LoRA", models_dir / "loras/Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", 700_000_000),
                    ("Multiple-Angles LoRA", models_dir / "loras/qwen-image-edit-2511-multiple-angles-lora.safetensors", 200_000_000),
                ],
            },
            "03_vecshape": {
                "needs_comfy": True,
                "workflow": "03_vecshape_coarse.json",
                "nodes": ["VecShapeModelLoader", "VecShapeSampler", "VecShapeDecode", "RemoveBackground"],
                "files": [
                    ("VecShape DiT", models_dir / "VecShape_int8/dit/model.safetensors", 1_000_000_000),
                    ("VecShape VAE", models_dir / "VecShape_int8/vae_decoder/model.safetensors", 500_000_000),
                    ("BiRefNet", models_dir / "background_removal/birefnet.safetensors", 100_000_000),
                ],
            },
            "04_direct3d_v3": {
                "needs_comfy": True,
                "workflow": "04_direct3d_v3_multiview.json",
                "nodes": ["Direct3DRefineMultiviewClean", "UTXLoadMeshV2"],
                "files": [
                    ("Direct3D-V3 1536", d3d_dir / "shape_transformers_1536/model.safetensors", 1_000_000_000),
                    ("Direct3D-V3 Encoder", d3d_dir / "image_encoder/model.safetensors", 1_000_000_000),
                ],
            },
            "05_cleanup": {
                "needs_comfy": True,
                "workflow": "05_watertight_lodtailor.json",
                "nodes": ["WTiVoNativeMeshToMesh", "LODTailorTheMeshTrimmer", "LODTailorBakeForger"],
                "files": [("Blender 4.2", blender_exe, 1_000_000)],
            },
            "05b_retopo": {
                "needs_comfy": False,
                "workflow": None,
                "nodes": [],
                "files": [
                    ("Blender 4.2", blender_exe, 1_000_000),
                    ("Face-Priority Retopo", ROOT / "scripts/character_retopo.py", 500),
                    ("Blender Retopo Worker", ROOT / "scripts/blender_face_retopo.py", 500),
                    ("LATO.2 Python env", lato_py, 10_000),
                ],
            },
            "06_texture": {
                "needs_comfy": True,
                "workflow": "06_ultratex_flux2_klein.json",
                "nodes": ["UTXUnwrapMeshUVV25", "UTXPrepareTextureV25", "UTXGenerateTextureViewsV23", "UTXFastSurfaceTextureBaker", "UnetLoaderGGUF"],
                "files": [
                    ("FLUX.2 Klein 9B Q4", models_dir / "diffusion_models/flux-2-klein-base-9b-Q4_0.gguf", 4_000_000_000),
                    ("Qwen3-8B GGUF", models_dir / "text_encoders/Qwen3-8B-Q4_K_M.gguf", 4_000_000_000),
                    ("FLUX2 VAE", models_dir / "vae/flux2-vae.safetensors", 200_000_000),
                    ("UltraTex Albedo LoRA", models_dir / "loras/ultratex_flux2.safetensors", 200_000_000),
                    ("UltraTex MR LoRA", models_dir / "loras/ultratex_flux2_mr.safetensors", 200_000_000),
                    ("UltraTex Decoder", models_dir / "ultratex/ultratex_flux2_decoder.pt", 50_000_000),
                ],
            },
            "07_rig": {
                "needs_comfy": True,
                "workflow": "07_skintokens_rig.json",
                "nodes": ["SkinTokensModelLoader", "SkinTokensGenerator"],
                "files": [
                    ("SkinTokens INT8", models_dir / "checkpoints/skintokens_int8_convrot.safetensors", 500_000_000),
                ],
            },
            "08_anim": {
                "needs_comfy": True,
                "workflow": "08_hymotion_anim.json",
                "nodes": ["HYMotionDiTLoader", "HYMotionTextEncoderLoader", "HYMotionSampler", "HYMotionModularExportFBX"],
                "files": [
                    ("HY-Motion 1.0", models_dir / "hymotion/HY-Motion-1.0/latest.ckpt", 3_500_000_000),
                    ("CLIP ViT-L/14", models_dir / "text_encoders/clip-vit-large-patch14.safetensors", 1_000_000_000),
                    ("Qwen3-8B GGUF", models_dir / "text_encoders/Qwen3-8B-Q4_K_M.gguf", 4_000_000_000),
                ],
            },
            "09_export": {
                "needs_comfy": False,
                "workflow": None,
                "nodes": [],
                "files": [
                    ("Blender 4.2", blender_exe, 1_000_000),
                    ("Export Script", ROOT / "scripts/blender_export_stage.py", 500),
                ],
            },
        }

        report: dict[str, dict[str, Any]] = {}
        for sid, spec in stage_specs.items():
            missing: list[str] = []
            waiting: list[str] = []

            if spec["workflow"] and not (WORKFLOWS_DIR / spec["workflow"]).is_file():
                missing.append(f"workflow {spec['workflow']}")

            for label, fpath, min_bytes in spec["files"]:
                part_path = Path(str(fpath) + ".part")
                if fpath.is_file() and fpath.stat().st_size >= min_bytes:
                    continue
                if part_path.is_file():
                    gb = part_path.stat().st_size / (1024**3)
                    exp_gb = min_bytes / (1024**3)
                    waiting.append(f"pobieranie {label} ({gb:.1f}/{exp_gb:.0f} GB)")
                else:
                    missing.append(f"brak {label}")

            if spec["needs_comfy"]:
                if not comfy_online:
                    waiting.append("ComfyUI API offline")
                elif registered_nodes:
                    for n in spec["nodes"]:
                        if n not in registered_nodes:
                            missing.append(f"brak noda {n}")

            if missing:
                level = "red"
                summary = "; ".join(missing[:2])
            elif waiting:
                level = "yellow"
                summary = "; ".join(waiting[:2])
            else:
                level = "green"
                summary = "Gotowy"

            report[sid] = {
                "level": level,
                "summary": summary,
                "missing": missing,
                "waiting": waiting,
            }
        return report

    async def start_comfyui(self, gpu: int = 0, avoid_lowvram: bool = False) -> dict[str, Any]:
        w = self._worker(gpu)
        alive, _ = await self.comfy_alive(gpu)
        if alive:
            return {"status": "already_running", "gpu": w["gpu"], "url": w["url"]}
        launcher: Path = w["launcher"]
        if not launcher.is_file():
            return {"status": "error", "gpu": w["gpu"], "message": f"Launcher missing: {launcher}"}
        log_file = ROOT / (f"comfyui_api_gpu{w['gpu']}.log")
        try:
            fh = open(log_file, "a", encoding="utf-8")
        except PermissionError:
            log_file = ROOT / "logs" / f"comfyui_api_gpu{w['gpu']}_{int(time.time())}.log"
            log_file.parent.mkdir(parents=True, exist_ok=True)
            fh = open(log_file, "a", encoding="utf-8")
        try:
            free_commit = get_free_commit_gb()
            extra_flags: list[str] = []
            if avoid_lowvram:
                # GGUF models (FLUX.2 Klein 9B = 5.4GB) crash in ComfyUI-GGUF unpatch_model() under --lowvram partially_load.
                # Give them clean NORMAL_VRAM capped safely below free Windows commit!
                if free_commit < 24.0:
                    safe_vram_gb = max(8.5, min(14.0, free_commit - 2.5))
                    reserve_gb = max(2.0, round(24.0 - safe_vram_gb, 1))
                    extra_flags = ["--disable-cuda-malloc", "--reserve-vram", str(reserve_gb)]
            elif free_commit < 24.0:
                # On Windows WDDM, CUDA VRAM allocations also consume Windows Commit Charge.
                # Cap ComfyUI VRAM cleanly below available commit so it never hits WDDM OOM!
                safe_vram_gb = max(4.0, min(14.0, free_commit - 7.0))
                reserve_gb = max(2.0, round(24.0 - safe_vram_gb, 1))
                extra_flags = ["--lowvram", "--disable-cuda-malloc", "--reserve-vram", str(reserve_gb)]
            api_bat = ROOT / "start_comfyui_api.bat"
            cmd = ["cmd", "/c", str(api_bat), str(w["port"]), str(w["gpu"]), *extra_flags]
            proc = subprocess.Popen(
                cmd,
                cwd=str(self.comfy_dir),
                stdout=fh,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )
        finally:
            fh.close()
        w["proc"] = proc
        w["lowvram"] = ("--lowvram" in extra_flags)
        w["stages_run"].clear()
        w["last_stage"] = None
        return {"status": "starting", "gpu": w["gpu"], "pid": proc.pid, "url": w["url"], "log": str(log_file), "lowvram": w["lowvram"]}

    async def start_all_comfyui(self) -> dict[str, Any]:
        r0 = await self.start_comfyui(0)
        r1 = await self.start_comfyui(1)
        return {"gpu0": r0, "gpu1": r1}

    async def wait_for_comfy(self, timeout_s: float = 90.0, gpu: int = 0, run_id: str | None = None) -> bool:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if self.is_cancelled(run_id):
                raise asyncio.CancelledError("Cancelled by user")
            alive, _ = await self.comfy_alive(gpu)
            if alive:
                return True
            await asyncio.sleep(1.0)
        return False

    def _kill_comfyui_on_port(self, gpu: int = 0) -> int:
        """Stop only the process listening on the selected ComfyUI worker's TCP port (Windows)."""
        w = self._worker(gpu)
        port = w["port"]
        proc = w.get("proc")
        if proc and proc.poll() is None:
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=8)
            except Exception:
                pass
            w["proc"] = None
        if sys.platform != "win32":
            return 0
        try:
            ps = (
                f"$conns = Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue; "
                "$pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique; "
                "foreach ($p in $pids) { if ($p -gt 4) { Stop-Process -Id $p -Force -ErrorAction SilentlyContinue; Write-Output $p } }"
            )
            res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=10)
            killed = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip().isdigit()]
            return len(killed)
        except Exception:
            return 0

    async def restart_comfyui(self, state: dict[str, Any], stage_id: str, reason: str, gpu: int = 0, avoid_lowvram: bool = False) -> None:
        w = self._worker(gpu)
        self.set_stage(state, stage_id, detail=f"Restart ComfyUI GPU{w['gpu']} ({reason})...")
        self.log(state, stage_id, f"[ComfyUI Guard GPU{w['gpu']}] Restarting cleanly ({reason})...")
        await asyncio.to_thread(self._kill_comfyui_on_port, gpu)
        for _ in range(12):
            alive, _ = await self.comfy_alive(gpu)
            if not alive:
                break
            await asyncio.sleep(0.5)
        res = await self.start_comfyui(gpu, avoid_lowvram=avoid_lowvram)
        if res.get("status") == "error":
            raise RuntimeError(f"Failed to start ComfyUI GPU{w['gpu']}: {res.get('message')}")
        ok = await self.wait_for_comfy(timeout_s=90.0, gpu=gpu, run_id=state["id"])
        if not ok:
            raise RuntimeError(f"ComfyUI GPU{w['gpu']} did not come back online at {w['url']} within 90s.")
        self.log(state, stage_id, f"[ComfyUI Guard GPU{w['gpu']}] Online and clean at {w['url']} (lowvram={res.get('lowvram')})")

    async def ensure_comfy_ready(self, state: dict[str, Any], stage_id: str, gpu: int = 0) -> None:
        w = self._worker(gpu)
        avoid_lv = (stage_id == "06_texture")
        alive, _ = await self.comfy_alive(gpu)
        if not alive:
            self.log(state, stage_id, f"[ComfyUI Guard GPU{w['gpu']}] Offline — launching automatically...")
            await self.restart_comfyui(state, stage_id, "auto-start", gpu=gpu, avoid_lowvram=avoid_lv)
            return
        if stage_id in ("04_direct3d_v3", "06_texture"):
            await self.free_comfy_vram(state, stage_id, gpu=gpu)
            _, stats2 = await self.comfy_alive(gpu)
            torch_vram_gb = 0.0
            try:
                devs = (stats2 or {}).get("devices") or []
                if devs:
                    torch_vram_gb = float(devs[0].get("torch_vram_total", 0)) / (1024 ** 3)
            except Exception:
                pass
            prev_other = [s for s in w["stages_run"] if s != stage_id]
            low_commit_restart = (stage_id == "04_direct3d_v3" and get_free_commit_gb() < 20.0 and bool(w["stages_run"]))
            wrong_vram_mode = (stage_id == "06_texture" and bool(w.get("lowvram")))
            if prev_other or torch_vram_gb > 1.5 or low_commit_restart or wrong_vram_mode:
                await self.restart_comfyui(
                    state,
                    stage_id,
                    f"clean heap before {stage_id} (prev={sorted(w['stages_run'])}, lowvram={w.get('lowvram')}, commit={get_free_commit_gb():.1f}GB)",
                    gpu=gpu,
                    avoid_lowvram=avoid_lv,
                )
        elif w.get("last_stage") and w["last_stage"] != stage_id:
            # Switching to a different model family on this GPU -> free previous VRAM before loading new weights
            await self.free_comfy_vram(state, stage_id, gpu=gpu)

    def start_blender(self) -> dict[str, Any]:
        port = int(self.cfg["blender"].get("mcp_port", 9876))
        if port_open("127.0.0.1", port):
            return {"status": "already_running", "port": port}
        exe = Path(self.cfg["blender"]["executable"])
        if not exe.is_file():
            return {"status": "error", "message": f"Blender executable not found: {exe}"}
        proc = subprocess.Popen(
            [str(exe)],
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS,
            close_fds=True,
        )
        return {"status": "starting", "pid": proc.pid, "port": port}

    async def free_comfy_vram(self, state: dict[str, Any], stage_id: str, gpu: int = 0) -> None:
        w = self._worker(gpu)
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as sess:
                await sess.post(f"{w['url']}/free", json={"unload_models": True, "free_memory": True})
            self.log(state, stage_id, f"[GPU{w['gpu']}] Freed ComfyUI VRAM cache (/free)")
        except Exception:
            pass

    async def upload_to_comfy_input(self, local_file: Path, prefix_name: str) -> str:
        self.comfy_input_dir.mkdir(parents=True, exist_ok=True)
        dest_name = f"{prefix_name}_{local_file.name}"
        dest = self.comfy_input_dir / dest_name
        shutil.copy2(local_file, dest)
        return dest_name

    async def _run_comfy_workflow_once(
        self,
        state: dict[str, Any],
        stage_id: str,
        workflow: dict[str, Any],
        gpu: int = 0,
    ) -> dict[str, Any]:
        w = self._worker(gpu)
        base_url = w["url"]
        client_id = str(uuid.uuid4())
        ws_url = base_url.replace("http://", "ws://").replace("https://", "wss://") + f"/ws?clientId={client_id}"
        timeout = aiohttp.ClientTimeout(total=3600)
        finished_prompt = False
        async with w["lock"]:
            w["busy_run_id"] = state["id"]
            w["busy_stage_id"] = stage_id
            try:
                async with aiohttp.ClientSession(timeout=timeout) as sess:
                    async with sess.ws_connect(ws_url, max_msg_size=0) as ws:
                        async with sess.post(f"{base_url}/prompt", json={"prompt": workflow, "client_id": client_id}) as resp:
                            if resp.status != 200:
                                txt = await resp.text()
                                raise RuntimeError(f"ComfyUI GPU{w['gpu']} /prompt rejected ({resp.status}): {txt[:600]}")
                            queued = await resp.json()
                            prompt_id = queued["prompt_id"]
                        self.log(state, stage_id, f"[GPU{w['gpu']}] Queued prompt_id={prompt_id}")

                        async for msg in ws:
                            if self.is_cancelled(state["id"]):
                                await sess.post(f"{base_url}/interrupt")
                                raise asyncio.CancelledError("Cancelled by user")
                            if msg.type != aiohttp.WSMsgType.TEXT:
                                continue
                            data = json.loads(msg.data)
                            mtype = data.get("type")
                            mdata = data.get("data", {})
                            if mtype == "executing":
                                if mdata.get("prompt_id") == prompt_id:
                                    node_id = mdata.get("node")
                                    if node_id is None:
                                        finished_prompt = True
                                        break
                                    title = workflow.get(str(node_id), {}).get("_meta", {}).get("title") or workflow.get(str(node_id), {}).get("class_type", str(node_id))
                                    self.set_stage(state, stage_id, detail=f"[GPU{w['gpu']}] {title}")
                                    self.log(state, stage_id, f"[GPU{w['gpu']}] Node [{node_id}] {title}")
                            elif mtype == "progress":
                                val = mdata.get("value", 0)
                                mx = max(1, mdata.get("max", 1))
                                pct = int(round(100 * val / mx))
                                self.broadcast("progress", {
                                    "run_id": state["id"],
                                    "stage_id": stage_id,
                                    "gpu": w["gpu"],
                                    "value": val,
                                    "max": mx,
                                    "percent": pct,
                                })
                            elif mtype == "execution_error":
                                if mdata.get("prompt_id") == prompt_id:
                                    err_msg = mdata.get("exception_message") or str(mdata)
                                    raise RuntimeError(f"ComfyUI GPU{w['gpu']} execution_error at node {mdata.get('node_id')}: {err_msg}")

                        if not finished_prompt:
                            raise aiohttp.ClientConnectionError(f"ComfyUI GPU{w['gpu']} WebSocket closed unexpectedly mid-stage (native crash)")

                        async with sess.get(f"{base_url}/history/{prompt_id}") as hresp:
                            hist = await hresp.json()
                            w["stages_run"].add(stage_id)
                            w["last_stage"] = stage_id
                            return hist.get(prompt_id, {})
            finally:
                if w["busy_run_id"] == state["id"]:
                    w["busy_run_id"] = None
                    w["busy_stage_id"] = None

    async def run_comfy_workflow(
        self,
        state: dict[str, Any],
        stage_id: str,
        workflow: dict[str, Any],
        gpu: int = 0,
    ) -> dict[str, Any]:
        for attempt in (1, 2):
            try:
                return await self._run_comfy_workflow_once(state, stage_id, workflow, gpu=gpu)
            except (aiohttp.ClientError, ConnectionResetError, OSError) as exc:
                if attempt >= 2 or self.is_cancelled(state["id"]):
                    raise
                self.log(
                    state,
                    stage_id,
                    f"[ComfyUI Guard GPU{gpu}] Connection lost ({exc}) — auto-restarting GPU{gpu} and retrying (2/2)...",
                )
                await self.restart_comfyui(state, stage_id, "crash recovery retry", gpu=gpu)
        raise RuntimeError("Unreachable")

    def _collect_comfy_outputs(
        self,
        history_entry: dict[str, Any],
        dest_dir: Path,
        state: dict[str, Any],
        stage_id: str,
        prefix_filter: str | None = None,
        artifact_label: str | None = None,
        since_ts: float | None = None,
    ) -> list[Path]:
        dest_dir.mkdir(parents=True, exist_ok=True)
        saved: list[Path] = []
        outputs = history_entry.get("outputs", {})
        for _, node_out in outputs.items():
            for key in ("images", "3d", "meshes", "fbx", "files", "result"):
                items = node_out.get(key)
                if not isinstance(items, list):
                    continue
                for item in items:
                    if isinstance(item, dict) and "filename" in item:
                        sub = item.get("subfolder", "")
                        fn = item["filename"]
                        src = self.comfy_output_dir / sub / fn if sub else self.comfy_output_dir / fn
                        if src.is_file():
                            dst = dest_dir / fn
                            shutil.copy2(src, dst)
                            saved.append(dst)
                            self.add_artifact(state, stage_id, dst, artifact_label)
                    elif isinstance(item, str) and Path(item).is_file():
                        src = Path(item)
                        dst = dest_dir / src.name
                        shutil.copy2(src, dst)
                        saved.append(dst)
                        self.add_artifact(state, stage_id, dst, artifact_label)
        # Fallback: scan ComfyUI/output/<prefix_filter> for newest GLB/FBX/PNG written in last 180s
        if not saved and prefix_filter:
            pf = Path(prefix_filter)
            scan_dir = self.comfy_output_dir / pf.parent
            prefix_stem = pf.name.lower()
            if scan_dir.is_dir():
                now = time.time()
                min_mtime = (since_ts - 2.0) if since_ts is not None else (now - 180.0)
                candidates = [
                    f for f in scan_dir.iterdir()
                    if f.is_file()
                    and f.stat().st_mtime >= min_mtime
                    and f.suffix.lower() in (".glb", ".gltf", ".fbx", ".obj", ".png", ".npz")
                ]
                matched = [f for f in candidates if prefix_stem and f.name.lower().startswith(prefix_stem)]
                picked = matched if matched else candidates
                for src in sorted(picked, key=lambda x: x.stat().st_mtime)[-4:]:
                    dst = dest_dir / src.name
                    shutil.copy2(src, dst)
                    saved.append(dst)
                    self.add_artifact(state, stage_id, dst, artifact_label)
        return saved

    def _find_latest_mesh(self, state: dict[str, Any], preferred_stages: list[str]) -> Path | None:
        run_dir = self._run_dir(state["id"])
        for sid in preferred_stages:
            arts = state["stages"].get(sid, {}).get("artifacts", [])
            for a in reversed(arts):
                if a["ext"] in (".glb", ".gltf", ".obj", ".fbx"):
                    p = run_dir / a["rel_path"]
                    if p.is_file():
                        return p
        return None

    def _find_stage_images(self, state: dict[str, Any], stage_id: str) -> list[Path]:
        run_dir = self._run_dir(state["id"])
        out = []
        for a in state["stages"].get(stage_id, {}).get("artifacts", []):
            if a["ext"] in (".png", ".jpg", ".jpeg", ".webp"):
                p = run_dir / a["rel_path"]
                if p.is_file():
                    out.append(p)
        return out

    def _load_wf(self, filename: str) -> dict[str, Any]:
        p = WORKFLOWS_DIR / filename
        if not p.is_file():
            raise FileNotFoundError(f"Workflow template missing: {p}")
        return copy.deepcopy(json.loads(p.read_text(encoding="utf-8")))

    async def _run_subprocess_stream(self, state: dict[str, Any], stage_id: str, cmd: list[str], env: dict[str, str] | None = None) -> None:
        self.log(state, stage_id, "$ " + " ".join(cmd))
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=env,
        )
        assert proc.stdout is not None
        while True:
            if self.is_cancelled(state["id"]):
                proc.terminate()
                raise asyncio.CancelledError("Cancelled by user")
            raw = await proc.stdout.readline()
            if not raw:
                break
            line = raw.decode("utf-8", errors="replace").rstrip()
            if line:
                self.log(state, stage_id, line)
                m = re.search(r"\[(?:lato2|retopo) progress\]\s+(\d+)\s+(.*)", line)
                if m:
                    pct = int(m.group(1))
                    self.set_stage(state, stage_id, detail=m.group(2))
                    self.broadcast("progress", {"run_id": state["id"], "stage_id": stage_id, "value": pct, "max": 100, "percent": pct})
        rc = await proc.wait()
        if rc != 0:
            raise RuntimeError(f"Command exited with code {rc}")

    def _find_utx_view_manifest(self, state_id: str, subdir_prefix: str, since_ts: float) -> Path | None:
        base = self.comfy_output_dir / state_id / "06_texture"
        if not base.is_dir():
            return None
        cands = []
        for p in base.glob(f"{subdir_prefix}_*/views.utx.json"):
            if p.is_file() and p.stat().st_mtime >= since_ts - 2.0:
                cands.append(p)
        if not cands:
            cands = list(base.glob(f"{subdir_prefix}_*/views.utx.json"))
        if not cands:
            return None
        return sorted(cands, key=lambda x: x.stat().st_mtime)[-1]

    async def pick_gpu_for_stage(self, run_id: str, stage_id: str, forced_gpu: int | None = None) -> int:
        if forced_gpu in (0, 1):
            alive, _ = await self.comfy_alive(forced_gpu)
            return forced_gpu if alive else 0
        self._prune_tasks()
        alive1, _ = await self.comfy_alive(1)
        if not alive1:
            return 0
        # When 2 distinct runs are executing simultaneously, stick each run to its assigned GPU slot
        if len(self.active_tasks) > 1 and run_id in self.run_gpu_slot:
            return self.run_gpu_slot[run_id]
        # Single active run with Dual-GPU online: keep VecShape/SkinTokens/HY-Motion isolated on GPU 1
        # (unless GPU 1 is currently busy running background HY-Motion for this run)
        if stage_id in {"03_vecshape", "07_rig", "08_anim"}:
            if stage_id != "08_anim" and self._worker(1)["lock"].locked():
                return 0
            return 1
        return 0

    async def execute_stage(self, state: dict[str, Any], stage_id: str, forced_gpu: int | None = None) -> None:
        run_dir = self._run_dir(state["id"])
        stage_dir = run_dir / stage_id
        stage_dir.mkdir(parents=True, exist_ok=True)
        seed = int(state.get("seed", 42))
        char_slug = state["slug"]
        prompt = state["prompt"]
        anim_prompt = state.get("anim_prompt") or "A game character walks forward calmly and performs an idle stance."
        vert_num = int(state.get("vert_num", 10000))

        self.set_stage(state, stage_id, status="running", started_at=time.time(), error=None, detail="Starting...")
        comfy_stages = {"01_concept", "02_turnaround", "03_vecshape", "04_direct3d_v3", "05_cleanup", "06_texture", "07_rig", "08_anim"}
        gpu = await self.pick_gpu_for_stage(state["id"], stage_id, forced_gpu=forced_gpu) if stage_id in comfy_stages else 0
        used_gpus: set[int] = {gpu} if stage_id in comfy_stages else set()
        self.log(state, stage_id, f"=== Starting stage {stage_id} (GPU{gpu}) ===" if stage_id in comfy_stages else f"=== Starting stage {stage_id} ===")

        if stage_id in comfy_stages and stage_id != "06_texture":
            # Low Windows commit guard: free sibling idle worker if commit headroom is tight before heavy stages
            if stage_id in {"01_concept", "02_turnaround", "04_direct3d_v3"} and get_free_commit_gb() < 16.0:
                other = 1 if gpu == 0 else 0
                if not self._worker(other)["lock"].locked():
                    await self.free_comfy_vram(state, stage_id, gpu=other)
            await self.ensure_comfy_ready(state, stage_id, gpu=gpu)

        t0 = time.time()
        try:
            if stage_id == "01_concept":
                wf = self._load_wf("01_qwen_concept.json")
                pose_mode = normalize_pose_mode(state.get("pose_mode"))
                if pose_mode == "creature_neutral":
                    full_prompt = (
                        f"Full body 3D game animal creature concept art of {prompt}, natural neutral standing side-three-quarter pose "
                        "showing full body, head, legs, hooves or feet and tail completely visible inside frame with generous margins, "
                        "standing squarely on flat ground, anatomically accurate proportions, "
                        "crisp neutral studio lighting, solid light gray background, clean silhouette, detailed PBR fur, feathers or skin materials"
                    )
                    neg_prompt = (
                        "blurry, cropped legs, cropped tail, cropped head, humanoid arms, human hands, human body, T-pose, "
                        "sitting, lying down, jumping, dynamic action pose, saddle, rider, cluttered background, grass, ground plane, text, watermark"
                    )
                elif pose_mode == "a_pose_wide":
                    full_prompt = (
                        f"Full body 3D game character concept art of {prompt}, symmetrical wide A-pose "
                        "with arms raised away from body at 45 degrees, open hands with all five fingers clearly separated and slightly spread, "
                        "palms facing inward-down, facing straight forward, feet shoulder-width apart, head to boots completely visible, "
                        "empty hands, crisp neutral studio lighting, solid light gray background, clean silhouette, detailed PBR materials"
                    )
                    neg_prompt = (
                        "blurry, cropped feet, cropped hands, cropped fingers, arms pressed to body, hands touching hips, "
                        "clenched fists, fused fingers, weapon in hand, dynamic action pose, asymmetrical pose, cluttered background, text, watermark"
                    )
                else:
                    full_prompt = (
                        f"Full body 3D game character concept art of {prompt}, symmetrical T-pose, "
                        "arms extended straight out horizontally to the sides at 90 degrees, "
                        "open hands with all five fingers clearly separated and slightly spread, "
                        "palms strictly facing downward toward the floor with thumbs pointing forward, "
                        "full wingspan completely visible inside frame with generous margins on left and right, "
                        "facing straight forward, feet shoulder-width apart, head to boots completely visible, "
                        "empty hands, crisp neutral studio lighting, solid light gray background, clean silhouette, detailed PBR materials"
                    )
                    neg_prompt = (
                        "blurry, cropped feet, cropped hands, cropped fingers, arms at sides, hands touching hips, "
                        "hands near skirt, palms facing forward, hands facing camera, clenched fists, fused fingers, "
                        "weapon in hand, dynamic action pose, asymmetrical pose, cluttered background, text, watermark"
                    )
                self.log(state, stage_id, f"Pose mode: {pose_mode}")
                wf["5"]["inputs"]["text"] = full_prompt
                if "6" in wf and "inputs" in wf["6"]:
                    wf["6"]["inputs"]["text"] = neg_prompt
                wf["8"]["inputs"]["seed"] = seed
                wf["10"]["inputs"]["filename_prefix"] = f"{state['id']}/01_concept/concept_front"
                hist = await self.run_comfy_workflow(state, stage_id, wf, gpu=gpu)
                saved = self._collect_comfy_outputs(hist, stage_dir, state, stage_id, f"{state['id']}/01_concept/concept_front")
                if not saved:
                    raise RuntimeError("No concept image returned by ComfyUI")

            elif stage_id == "02_turnaround":
                concepts = self._find_stage_images(state, "01_concept")
                if not concepts:
                    raise RuntimeError("Stage 01 concept image not found. Run 01_concept first.")
                front_img = concepts[0]
                comfy_img = await self.upload_to_comfy_input(front_img, state["id"])
                pose_mode = normalize_pose_mode(state.get("pose_mode"))
                if pose_mode == "creature_neutral":
                    pose_desc = "exact same neutral standing animal pose, anatomy, markings and proportions"
                    views = [
                        ("back", f"<sks> back view eye-level shot full-body shot, keep {pose_desc}, entire creature inside frame, neutral gray background"),
                        ("left", f"<sks> left side profile view eye-level shot full-body shot, keep {pose_desc}, entire creature inside frame, neutral gray background"),
                        ("right", f"<sks> right side profile view eye-level shot full-body shot, keep {pose_desc}, entire creature inside frame, neutral gray background"),
                    ]
                else:
                    if pose_mode == "a_pose_wide":
                        pose_desc = "symmetrical wide 45-degree A-pose with arms away from body and open spread fingers"
                    else:
                        pose_desc = "symmetrical T-pose with arms extended horizontally at 90 degrees and open spread fingers"
                    views = [
                        ("back", f"<sks> back view eye-level shot full-body shot, keep exact character outfit, proportions, {pose_desc}, full wingspan inside frame, neutral gray background"),
                        ("left", f"<sks> left side view eye-level shot full-body shot, keep exact character outfit, proportions, {pose_desc}, neutral gray background"),
                        ("right", f"<sks> right side view eye-level shot full-body shot, keep exact character outfit, proportions, {pose_desc}, neutral gray background"),
                    ]
                for idx, (vname, vprompt) in enumerate(views):
                    self.set_stage(state, stage_id, detail=f"[GPU{gpu}] Generating {vname} view ({idx + 1}/3)")
                    wf = self._load_wf("02_qwen_turnaround.json")
                    wf["8"]["inputs"]["image"] = comfy_img
                    wf["10"]["inputs"]["prompt"] = vprompt
                    wf["15"]["inputs"]["seed"] = seed + idx + 1
                    wf["17"]["inputs"]["filename_prefix"] = f"{state['id']}/02_turnaround/view_{vname}"
                    hist = await self.run_comfy_workflow(state, stage_id, wf, gpu=gpu)
                    self._collect_comfy_outputs(hist, stage_dir, state, stage_id, f"{state['id']}/02_turnaround/view_{vname}")

            elif stage_id == "03_vecshape":
                concepts = self._find_stage_images(state, "01_concept")
                if not concepts:
                    raise RuntimeError("Stage 01 concept image missing.")
                comfy_img = await self.upload_to_comfy_input(concepts[0], state["id"])
                wf = self._load_wf("03_vecshape_coarse.json")
                wf["1"]["inputs"]["image"] = comfy_img
                wf["5"]["inputs"]["seed"] = seed
                wf["7"]["inputs"]["filename_prefix"] = f"{state['id']}/03_vecshape/coarse_mesh"
                hist = await self.run_comfy_workflow(state, stage_id, wf, gpu=gpu)
                self._collect_comfy_outputs(hist, stage_dir, state, stage_id, f"{state['id']}/03_vecshape/coarse_mesh")

            elif stage_id == "04_direct3d_v3":
                concepts = self._find_stage_images(state, "01_concept")
                turns = self._find_stage_images(state, "02_turnaround")
                coarse = self._find_latest_mesh(state, ["03_vecshape"])
                if not concepts or not coarse:
                    raise RuntimeError("Need 01_concept image and 03_vecshape mesh first.")
                front = await self.upload_to_comfy_input(concepts[0], state["id"])
                back = await self.upload_to_comfy_input(next((p for p in turns if "back" in p.name.lower()), concepts[0]), state["id"])
                left = await self.upload_to_comfy_input(next((p for p in turns if "left" in p.name.lower()), concepts[0]), state["id"])
                right = await self.upload_to_comfy_input(next((p for p in turns if "right" in p.name.lower()), concepts[0]), state["id"])
                wf = self._load_wf("04_direct3d_v3_multiview.json")
                wf["2"]["inputs"]["image"] = front
                wf["3"]["inputs"]["image"] = back
                wf["4"]["inputs"]["image"] = left
                wf["5"]["inputs"]["image"] = right
                wf["10"]["inputs"]["file_path"] = str(coarse)
                wf["11"]["inputs"]["seed"] = seed
                d3d_q = str(state.get("d3d_quality") or "1536").strip()
                free_c = get_free_commit_gb()
                if d3d_q == "1536" and free_c < 17.5:
                    self.log(state, stage_id, f"[Commit Guard] Free Windows commit is {free_c:.1f}GB (<17.5GB) — auto-using 1024 Cascade (~5M tris) to prevent Stage 1536 WDDM OOM")
                    d3d_q = "1024"
                if d3d_q == "1024":
                    wf["11"]["inputs"]["resolution"] = 1024
                    wf["11"]["inputs"]["max_tokens"] = 80000
                    wf["11"]["inputs"]["steps"] = 14
                    wf["11"]["inputs"]["stage_mode"] = "cascade"
                else:
                    wf["11"]["inputs"]["resolution"] = 1536
                    wf["11"]["inputs"]["max_tokens"] = 150000
                    wf["11"]["inputs"]["steps"] = 16
                    wf["11"]["inputs"]["stage_mode"] = "cascade"
                self.log(state, stage_id, f"[GPU{gpu}] Direct3D-V3 quality={d3d_q} (res={wf['11']['inputs']['resolution']}, steps={wf['11']['inputs']['steps']}, mode={wf['11']['inputs']['stage_mode']}, tokens={wf['11']['inputs']['max_tokens']})")
                wf["11"]["inputs"]["output_prefix"] = f"{state['id']}_refined"
                hist = await self.run_comfy_workflow(state, stage_id, wf, gpu=gpu)
                self._collect_comfy_outputs(hist, stage_dir, state, stage_id, f"Direct3D-V3/{state['id']}_refined")

            elif stage_id == "05_cleanup":
                src_mesh = self._find_latest_mesh(state, ["04_direct3d_v3", "03_vecshape"])
                if not src_mesh:
                    raise RuntimeError("No 3D mesh available from 04_direct3d_v3 or 03_vecshape.")
                wf = self._load_wf("05_watertight_lodtailor.json")
                wf["1"]["inputs"]["file_path"] = str(src_mesh)
                wf["7"]["inputs"]["filename_prefix"] = f"{state['id']}/05_cleanup/watertight_lowpoly"
                hist = await self.run_comfy_workflow(state, stage_id, wf, gpu=gpu)
                self._collect_comfy_outputs(hist, stage_dir, state, stage_id, f"{state['id']}/05_cleanup/watertight_lowpoly")

            elif stage_id == "05b_retopo":
                retopo_mode = (state.get("retopo_mode") or "face_adaptive").strip().lower()
                if retopo_mode == "lato2":
                    src_mesh = self._find_latest_mesh(state, ["05_cleanup", "04_direct3d_v3", "03_vecshape"])
                    if not src_mesh:
                        raise RuntimeError("No input mesh found for LATO.2 retopology.")
                    await self.free_comfy_vram(state, stage_id, gpu=0)
                    lato_verts = max(200, min(5000, vert_num))
                    cmd = [
                        sys.executable,
                        str(ROOT / "scripts" / "lato2_retopo.py"),
                        "--mesh_in", str(src_mesh),
                        "--out_dir", str(stage_dir),
                        "--vert_num", str(lato_verts),
                        "--seed", str(seed),
                        "--azimuth", "0",
                        "--elevation", "10",
                        "--output_name", f"{char_slug}_lato2.glb",
                    ]
                    if "05_cleanup" in str(src_mesh):
                        cmd.append("--no_solidify")
                    await self._run_subprocess_stream(state, stage_id, cmd)
                    out_glb = stage_dir / f"{char_slug}_lato2.glb"
                    if not out_glb.is_file():
                        raise RuntimeError("LATO.2 finished without writing output GLB.")
                    self.add_artifact(state, stage_id, out_glb, f"LATO.2 Retopo ({lato_verts} verts)")
                else:
                    src_mesh = self._find_latest_mesh(state, ["04_direct3d_v3", "05_cleanup", "03_vecshape"])
                    if not src_mesh:
                        raise RuntimeError("No input mesh found for Face-Priority character retopology.")
                    await self.free_comfy_vram(state, stage_id, gpu=0)
                    target_v = max(1500, min(30000, vert_num))
                    out_glb = stage_dir / f"{char_slug}_retopo.glb"
                    cmd = [
                        sys.executable,
                        str(ROOT / "scripts" / "character_retopo.py"),
                        "--mesh_in", str(src_mesh),
                        "--out_dir", str(stage_dir),
                        "--vert_num", str(target_v),
                        "--output_name", out_glb.name,
                    ]
                    if normalize_pose_mode(state.get("pose_mode")) == "creature_neutral":
                        cmd.append("--no_face_protect")
                    await self._run_subprocess_stream(state, stage_id, cmd)
                    if not out_glb.is_file():
                        raise RuntimeError("Face-Priority Retopo finished without writing output GLB.")
                    self.add_artifact(state, stage_id, out_glb, f"Face-Priority Retopo ({target_v} verts)")

            elif stage_id == "06_texture":
                concepts = self._find_stage_images(state, "01_concept")
                src_mesh = self._find_latest_mesh(state, ["05b_retopo", "05_cleanup", "04_direct3d_v3", "03_vecshape"])
                if not concepts or not src_mesh:
                    raise RuntimeError("Need 01_concept image and a 3D mesh for UltraTex.")
                comfy_img = await self.upload_to_comfy_input(concepts[0], state["id"])
                self._prune_tasks()
                alive0, _ = await self.comfy_alive(0)
                alive1, _ = await self.comfy_alive(1)
                split_wfs_ok = all((WORKFLOWS_DIR / fn).is_file() for fn in ("06a_utx_unwrap_uv.json", "06b_utx_albedo.json", "06c_utx_mr.json")) and (ROOT / "scripts" / "utx_merge_bake.py").is_file()
                can_dual_tex = (
                    forced_gpu is None
                    and len(self.active_tasks) <= 1
                    and alive1
                    and get_free_commit_gb() >= 18.0
                    and not self._worker(1)["lock"].locked()
                    and split_wfs_ok
                )
                if split_wfs_ok:
                    used_gpus = {0, 1} if can_dual_tex else {gpu}
                    mode_lbl = "Dual-GPU" if can_dual_tex else f"Split-Safe GPU{gpu}"
                    self.log(state, stage_id, f"[{mode_lbl}] Running isolated UltraTex (UV -> Albedo + MR without GGUF LoRA switching -> 2K PBR bake)!")
                    await self.ensure_comfy_ready(state, stage_id, gpu=0 if can_dual_tex else gpu)
                    if can_dual_tex:
                        await self.ensure_comfy_ready(state, stage_id, gpu=1)

                    primary_gpu = 0 if can_dual_tex else gpu
                    uv_mesh_local = stage_dir / "uv_unwrapped.glb"
                    # Step 1: Preserve seamless Face-Priority UVs from 05b_retopo when already present;
                    # only run UltraTex auto-unwrap (06a) when input mesh lacks UVs (e.g. LATO.2 / raw sculpt).
                    if glb_has_uvs(src_mesh):
                        shutil.copy2(src_mesh, uv_mesh_local)
                        self.log(state, stage_id, f"[{mode_lbl}] Preserving clean Face-Priority UVs from {src_mesh.name} (skipped destructive xatlas unwrap)")
                    else:
                        self.set_stage(state, stage_id, detail=f"[{mode_lbl}] UV Unwrap 2K (GPU{primary_gpu})...")
                        t_uv = time.time()
                        wf_uv = self._load_wf("06a_utx_unwrap_uv.json")
                        wf_uv["4"]["inputs"]["file_path"] = str(src_mesh)
                        wf_uv["7"]["inputs"]["filename_prefix"] = f"{state['id']}/06_texture/uv_unwrapped"
                        await self.run_comfy_workflow(state, stage_id, wf_uv, gpu=primary_gpu)
                        uv_candidates = []
                        uv_out_dir = self.comfy_output_dir / state["id"] / "06_texture"
                        if uv_out_dir.is_dir():
                            uv_candidates = sorted(
                                [p for p in uv_out_dir.glob("uv_unwrapped*.glb") if p.stat().st_mtime >= t_uv - 2.0],
                                key=lambda p: p.stat().st_mtime,
                            )
                        if not uv_candidates:
                            raise RuntimeError("Split UltraTex UV unwrap did not write uv_unwrapped.glb")
                        shutil.copy2(uv_candidates[-1], uv_mesh_local)

                    # Step 2: Albedo & MR in completely separate GGUF processes (parallel on Dual-GPU, or clean restart between them on Single-GPU -> ZERO unpatch_model crashes!)
                    t_par = time.time()
                    wf_alb = self._load_wf("06b_utx_albedo.json")
                    wf_alb["1"]["inputs"]["image"] = comfy_img
                    wf_alb["4"]["inputs"]["file_path"] = str(uv_mesh_local)
                    wf_alb["12"]["inputs"]["seed"] = seed
                    wf_alb["14"]["inputs"]["prefix"] = f"{state['id']}/06_texture/albedo_views"

                    wf_mr = self._load_wf("06c_utx_mr.json")
                    wf_mr["1"]["inputs"]["image"] = comfy_img
                    wf_mr["4"]["inputs"]["file_path"] = str(uv_mesh_local)
                    wf_mr["13"]["inputs"]["seed"] = seed
                    wf_mr["14"]["inputs"]["prefix"] = f"{state['id']}/06_texture/mr_views"

                    if can_dual_tex:
                        self.set_stage(state, stage_id, detail="[Dual-GPU] GPU0 Albedo + GPU1 MR rownolegle...")
                        await asyncio.gather(
                            self.run_comfy_workflow(state, stage_id, wf_alb, gpu=0),
                            self.run_comfy_workflow(state, stage_id, wf_mr, gpu=1),
                        )
                        await asyncio.gather(
                            self.free_comfy_vram(state, stage_id, gpu=0),
                            self.free_comfy_vram(state, stage_id, gpu=1),
                        )
                    else:
                        self.set_stage(state, stage_id, detail=f"[{mode_lbl}] Albedo 10-View (1/2)...")
                        await self.run_comfy_workflow(state, stage_id, wf_alb, gpu=primary_gpu)
                        # Fresh ComfyUI restart eliminates GGUF unpatch_model() crash completely!
                        await self.restart_comfyui(state, stage_id, "clean GGUF heap for MR pass", gpu=primary_gpu, avoid_lowvram=True)
                        self.set_stage(state, stage_id, detail=f"[{mode_lbl}] Metallic/Roughness 10-View (2/2)...")
                        await self.run_comfy_workflow(state, stage_id, wf_mr, gpu=primary_gpu)
                        await self.free_comfy_vram(state, stage_id, gpu=primary_gpu)

                    alb_manifest = self._find_utx_view_manifest(state["id"], "albedo_views", t_par)
                    mr_manifest = self._find_utx_view_manifest(state["id"], "mr_views", t_par)
                    if not alb_manifest or not mr_manifest:
                        raise RuntimeError(f"UltraTex view bundles missing (albedo={alb_manifest}, mr={mr_manifest})")

                    # Step 3: Fast 6s 2K PBR merge bake (always using ComfyUI venv Python!)
                    self.set_stage(state, stage_id, detail=f"[{mode_lbl}] Wypalanie PBR 2K (Albedo + MR)...")
                    stamp = datetime.now().strftime("%H%M%S")
                    out_glb = stage_dir / f"textured_character_pbr_{stamp}.glb"
                    bake_env = dict(os.environ)
                    bake_env["CUDA_VISIBLE_DEVICES"] = str(primary_gpu)
                    comfy_py = str(self.cfg["comfyui"].get("python") or sys.executable)
                    if not Path(comfy_py).is_file():
                        comfy_py = sys.executable
                    cmd = [
                        comfy_py,
                        str(ROOT / "scripts" / "utx_merge_bake.py"),
                        "--uv_mesh", str(uv_mesh_local),
                        "--albedo_manifest", str(alb_manifest),
                        "--mr_manifest", str(mr_manifest),
                        "--out_glb", str(out_glb),
                        "--texture_size", "2048",
                    ]
                    await self._run_subprocess_stream(state, stage_id, cmd, env=bake_env)
                    if not out_glb.is_file():
                        raise RuntimeError("UltraTex PBR merge bake did not write output GLB")
                    self.add_artifact(state, stage_id, out_glb, f"UltraTex PBR 2K ({mode_lbl}, seed {seed})")
                    # Clean up large temporary view bundles in ComfyUI/output
                    for mpath in (alb_manifest, mr_manifest):
                        try:
                            shutil.rmtree(mpath.parent, ignore_errors=True)
                        except Exception:
                            pass
                else:
                    await self.ensure_comfy_ready(state, stage_id, gpu=gpu)
                    wf = self._load_wf("06_ultratex_flux2_klein.json")
                    wf["1"]["inputs"]["image"] = comfy_img
                    wf["4"]["inputs"]["file_path"] = str(src_mesh)
                    wf["12"]["inputs"]["seed"] = seed
                    wf["13"]["inputs"]["seed"] = seed
                    wf["15"]["inputs"]["filename_prefix"] = f"{state['id']}/06_texture/textured_character"
                    t_tex = time.time()
                    hist = await self.run_comfy_workflow(state, stage_id, wf, gpu=gpu)
                    self._collect_comfy_outputs(
                        hist,
                        stage_dir,
                        state,
                        stage_id,
                        prefix_filter=f"{state['id']}/06_texture/textured_character",
                        artifact_label=f"UltraTex PBR 2K (seed {seed})",
                        since_ts=t_tex,
                    )

            elif stage_id == "07_rig":
                src_mesh = self._find_latest_mesh(state, ["06_texture", "05b_retopo", "05_cleanup", "04_direct3d_v3", "03_vecshape"])
                if not src_mesh:
                    raise RuntimeError("No mesh found for SkinTokens rigging.")
                wf = self._load_wf("07_skintokens_rig.json")
                wf["1"]["inputs"]["file_path"] = str(src_mesh)
                wf["3"]["inputs"]["seed"] = seed
                wf["4"]["inputs"]["filename_prefix"] = f"{state['id']}/07_rig/rigged_character"
                hist = await self.run_comfy_workflow(state, stage_id, wf, gpu=gpu)
                self._collect_comfy_outputs(hist, stage_dir, state, stage_id, f"{state['id']}/07_rig/rigged_character")

            elif stage_id == "08_anim":
                motions = normalize_anim_motions(state.get("anim_motions"), anim_prompt)
                total_m = len(motions)
                used_slugs: dict[str, int] = {}
                prepared_motions: list[tuple[int, str, str, float, str]] = []
                for idx, motion in enumerate(motions):
                    m_name = motion["name"]
                    m_prompt = motion["prompt"]
                    m_dur = float(motion["duration"])
                    base_slug = slugify(m_name)[:24]
                    cnt = used_slugs.get(base_slug, 0) + 1
                    used_slugs[base_slug] = cnt
                    m_slug = base_slug if cnt == 1 else f"{base_slug}_{cnt}"
                    prefix = f"{char_slug}_{m_slug}"
                    prepared_motions.append((idx, m_name, m_prompt, m_dur, prefix))

                # Skip already-generated motion FBX files on disk so Stage 08 is 100% resumable!
                pending_motions: list[tuple[int, str, str, float, str]] = []
                for item in prepared_motions:
                    idx, m_name, m_prompt, m_dur, prefix = item
                    existing_fbx = sorted(
                        [p for p in stage_dir.glob(f"{prefix}*.fbx") if p.is_file() and p.stat().st_size > 10240],
                        key=lambda p: p.stat().st_mtime,
                    )
                    if existing_fbx:
                        self.add_artifact(state, stage_id, existing_fbx[-1], f"{m_name} ({m_dur:.1f}s)")
                        self.log(state, stage_id, f"[Resume] Motion {idx + 1}/{total_m} ({m_name}) already exists -> skipping ({existing_fbx[-1].name})")
                    else:
                        pending_motions.append(item)

                # ALWAYS pre-encode any uncached HY-Motion prompts in an isolated process (on GPU1)
                # so CLIP + Qwen3-8B GGUF (~8.5 GB) exits cleanly and NEVER leaks Windows Commit inside ComfyUI!
                enc_script = ROOT / "scripts" / "hymotion_encode_prompts.py"
                if enc_script.is_file() and pending_motions:
                    import hashlib as _hl
                    wf_probe = self._load_wf("08_hymotion_anim.json")
                    clip_n = wf_probe.get("2", {}).get("inputs", {}).get("clip_name", "clip-vit-large-patch14.safetensors")
                    llm_n = wf_probe.get("2", {}).get("inputs", {}).get("llm_name", "Qwen3-8B-Q4_K_M.gguf")
                    cache_dir = ROOT / "cache" / "hymotion_embeds"
                    uncached = [
                        p for _, _, p, _, _ in pending_motions
                        if not (cache_dir / f"{_hl.sha256(f'{clip_n}|{llm_n}|{p}'.encode('utf-8')).hexdigest()[:24]}.pt").is_file()
                    ]
                    if uncached:
                        # Free idle GPU1 worker before isolated pre-encoder if Commit is below 24 GB
                        if get_free_commit_gb() < 24.0:
                            if not self._worker(1)["lock"].locked() and self._worker(1)["busy_run_id"] is None:
                                alive1_pre, _ = await self.comfy_alive(1)
                                if alive1_pre:
                                    await asyncio.to_thread(self._kill_comfyui_on_port, 1)
                                    await asyncio.sleep(1.0)
                        prompts_file = stage_dir / "_hymotion_prompts.json"
                        prompts_file.write_text(json.dumps(uncached, indent=2), encoding="utf-8")
                        self.set_stage(state, stage_id, detail=f"Kodowanie {len(uncached)} promptow HY-Motion (izolowany cache)...")
                        self.log(state, stage_id, f"[HY-Motion Cache] Pre-encoding {len(uncached)} uncached prompt(s) in isolated process (zero Commit leak)...")
                        comfy_py = str(self.cfg["comfyui"].get("python") or sys.executable)
                        if not Path(comfy_py).is_file():
                            comfy_py = sys.executable
                        enc_env = os.environ.copy()
                        enc_env["CUDA_VISIBLE_DEVICES"] = "1"
                        await self._run_subprocess_stream(
                            state,
                            stage_id,
                            [comfy_py, str(enc_script), "--prompts_json", str(prompts_file), "--clip_name", clip_n, "--llm_name", llm_n],
                            env=enc_env,
                        )
                        try:
                            prompts_file.unlink(missing_ok=True)
                        except Exception:
                            pass

                async def _run_motion_batch(items: list[tuple[int, str, str, float, str]], target_gpu: int) -> None:
                    if not items:
                        return
                    await self.ensure_comfy_ready(state, stage_id, gpu=target_gpu)
                    for idx, m_name, m_prompt, m_dur, prefix in items:
                        if self.is_cancelled(state["id"]):
                            raise asyncio.CancelledError("Cancelled by user")
                        self.set_stage(state, stage_id, detail=f"[GPU{target_gpu}] Ruch {idx + 1}/{total_m}: {m_name} ({m_dur:.1f}s)")
                        self.log(state, stage_id, f"[GPU{target_gpu}] --- Motion {idx + 1}/{total_m}: {m_name} ({m_dur:.1f}s) | {m_prompt} ---")
                        wf = self._load_wf("08_hymotion_anim.json")
                        wf["3"]["inputs"]["text"] = m_prompt
                        wf["4"]["inputs"]["duration"] = m_dur
                        wf["4"]["inputs"]["seed"] = seed + idx
                        wf["5"]["inputs"]["output_dir"] = f"{state['id']}/08_anim"
                        wf["5"]["inputs"]["filename_prefix"] = prefix
                        m_start = time.time()
                        hist = await self.run_comfy_workflow(state, stage_id, wf, gpu=target_gpu)
                        saved_fbx = self._collect_comfy_outputs(
                            hist,
                            stage_dir,
                            state,
                            stage_id,
                            prefix_filter=f"{state['id']}/08_anim/{prefix}",
                            artifact_label=f"{m_name} ({m_dur:.1f}s)",
                            since_ts=m_start,
                        )
                        # Pre-warm fast Stage 08 Character Preview GLB right away if 07_rig already exists
                        if saved_fbx and self._find_latest_mesh(state, ["07_rig"]):
                            fbx_rel = saved_fbx[-1].relative_to(run_dir).as_posix()
                            try:
                                prev_info = await self.build_motion_preview(state["id"], fbx_rel, m_name)
                                self.broadcast("motion_preview_ready", {"run_id": state["id"], "fbx_rel_path": fbx_rel, **prev_info})
                            except Exception as _pe:
                                self.log(state, stage_id, f"[Preview] Skipped live character preview for {m_name}: {_pe}")

                self._prune_tasks()
                alive1, _ = await self.comfy_alive(1)
                can_dual_anim = (
                    forced_gpu is None
                    and len(pending_motions) >= 2
                    and len(self.active_tasks) <= 1
                    and alive1
                    and get_free_commit_gb() >= 20.0
                )
                if not pending_motions:
                    self.log(state, stage_id, f"[Resume] All {total_m} motion FBX files already present!")
                elif can_dual_anim:
                    used_gpus = {0, 1}
                    batch0 = [item for i, item in enumerate(pending_motions) if i % 2 == 0]
                    batch1 = [item for i, item in enumerate(pending_motions) if i % 2 == 1]
                    self.log(state, stage_id, f"[Dual-GPU] Splitting {len(pending_motions)} pending motions across GPU0 ({len(batch0)}) + GPU1 ({len(batch1)})!")
                    await asyncio.gather(
                        _run_motion_batch(batch0, 0),
                        _run_motion_batch(batch1, 1),
                    )
                else:
                    await _run_motion_batch(pending_motions, gpu)

            elif stage_id == "09_export":
                src_mesh = self._find_latest_mesh(state, ["07_rig", "06_texture", "05b_retopo", "05_cleanup", "04_direct3d_v3", "03_vecshape"])
                if not src_mesh:
                    raise RuntimeError("No 3D mesh found to export in Blender.")
                tex_ref = self._find_latest_mesh(state, ["06_texture"])
                hp_ref = self._find_latest_mesh(state, ["04_direct3d_v3"])
                anim_entries = []
                for idx, a in enumerate(state["stages"].get("08_anim", {}).get("artifacts", [])):
                    if a.get("ext", "").lower() == ".fbx":
                        ap = run_dir / a["rel_path"]
                        if ap.is_file():
                            lbl = a.get("label") or a.get("filename") or f"motion_{idx + 1:02d}"
                            if lbl == a.get("filename"):
                                m_list = state.get("anim_motions") or []
                                lbl = m_list[idx]["name"] if idx < len(m_list) else f"motion_{idx + 1:02d}"
                            anim_entries.append({"name": lbl, "path": str(ap)})
                anims_json_path = stage_dir / "_anims_manifest.json"
                anims_json_path.write_text(json.dumps(anim_entries, indent=2), encoding="utf-8")

                blender_exe = self.cfg["blender"]["executable"]
                cmd = [
                    blender_exe,
                    "--background",
                    "--python-exit-code", "1",
                    "--python", str(ROOT / "scripts" / "blender_export_stage.py"),
                    "--",
                    "--input", str(src_mesh),
                    "--anims_json", str(anims_json_path),
                    "--out_dir", str(stage_dir),
                    "--name", char_slug,
                    "--height", "1.80",
                ]
                if tex_ref and tex_ref != src_mesh:
                    cmd.extend(["--textured_ref", str(tex_ref)])
                if hp_ref and hp_ref != src_mesh:
                    cmd.extend(["--highpoly_ref", str(hp_ref)])
                await self._run_subprocess_stream(state, stage_id, cmd)
                export_specs = [
                    (f"{char_slug}_scene.blend", f"{char_slug} (Blender Scene)"),
                    (f"{char_slug}_game_ready.fbx", f"{char_slug} Game-Ready FBX ({len(anim_entries)} anim)"),
                    (f"{char_slug}_game_ready.glb", f"{char_slug} Game-Ready GLB ({len(anim_entries)} anim)"),
                ]
                for fn, lbl in export_specs:
                    fp = stage_dir / fn
                    if fp.is_file():
                        self.add_artifact(state, stage_id, fp, lbl)

            # Keep hot models in VRAM on their assigned GPU across rerolls/repeats;
            # VRAM is automatically freed in ensure_comfy_ready when switching to a different stage.
            if stage_id in {"04_direct3d_v3", "06_texture"}:
                for ug in used_gpus:
                    await self.free_comfy_vram(state, stage_id, gpu=ug)

            elapsed = round(time.time() - t0, 1)
            self.set_stage(state, stage_id, status="done", finished_at=time.time(), elapsed_s=elapsed, detail=f"Done in {elapsed}s")
            self.log(state, stage_id, f"Completed in {elapsed}s")
        except asyncio.CancelledError:
            self.set_stage(state, stage_id, status="cancelled", detail="Cancelled")
            self.log(state, stage_id, "Cancelled by user")
            raise
        except Exception as e:
            elapsed = round(time.time() - t0, 1)
            self.set_stage(state, stage_id, status="error", finished_at=time.time(), elapsed_s=elapsed, error=str(e), detail=str(e)[:120])
            self.log(state, stage_id, f"ERROR: {e}")
            raise

    async def run_pipeline(self, run_id: str, stage_ids: list[str], step_by_step: bool | None = None, gpu_slot: int = 0) -> None:
        state = self.load_run(run_id)
        if not state:
            return
        if step_by_step is None:
            step_by_step = bool(state.get("step_by_step", True))
        self.cancel_flags.discard(run_id)
        self.active_states[run_id] = state
        self.run_gpu_slot[run_id] = gpu_slot
        state["status"] = "running"
        state["waiting_stage_id"] = None
        state["step_by_step"] = step_by_step
        self.save_run(state)
        bg_anim_task: asyncio.Task | None = None
        try:
            idx = 0
            while idx < len(stage_ids):
                if self.is_cancelled(run_id):
                    break
                sid = stage_ids[idx]
                live_step = bool(state.get("step_by_step", True))
                self._prune_tasks()
                alive1, _ = await self.comfy_alive(1)

                # Commit-safe Fast 02+03: run 02_turnaround on dedicated physical GPU1 (full 24.2 GB VRAM,
                # zero desktop spill -> ~3 min total!) alone so 32 GB Qwen Edit Commit never collides with
                # 20 GB VecShape Commit on 67.8 GB Windows Commit limit, then recycle GPU1 and run 03_vecshape (~70s)!
                if (
                    sid == "02_turnaround"
                    and idx + 1 < len(stage_ids)
                    and stage_ids[idx + 1] == "03_vecshape"
                    and state["stages"].get("03_vecshape", {}).get("status") != "done"
                    and len(self.active_tasks) <= 1
                ):
                    if get_free_commit_gb() < 40.0 and not self._worker(0)["lock"].locked():
                        self.log(state, "02_turnaround", f"[Commit Hygiene] Reclaiming GPU0 heap before 02_turnaround on GPU1 (free commit={get_free_commit_gb():.1f}GB)...")
                        await asyncio.to_thread(self._kill_comfyui_on_port, 0)
                        await asyncio.sleep(1.0)
                    if not alive1:
                        await self.start_comfyui(1)
                        for _ in range(40):
                            alive1, _ = await self.comfy_alive(1)
                            if alive1:
                                break
                            await asyncio.sleep(0.5)
                    target_02 = 1 if alive1 else 0
                    self.log(state, "02_turnaround", f"[Commit-Safe Fast] Running 02_turnaround on dedicated GPU{target_02} (full VRAM, >20GB Commit margin)...")
                    await self.execute_stage(state, "02_turnaround", forced_gpu=target_02)
                    # Immediately reclaim Qwen Edit's ~32 GB Commit before 03_vecshape & 04_direct3d_v3!
                    if not self._worker(target_02)["lock"].locked():
                        self.log(state, "02_turnaround", f"[Commit Hygiene] Recycling GPU{target_02} after 02_turnaround to reclaim ~32GB Commit (free now={get_free_commit_gb():.1f}GB)...")
                        await asyncio.to_thread(self._kill_comfyui_on_port, target_02)
                        await asyncio.sleep(1.0)
                        if target_02 == 1:
                            await self.start_comfyui(1)
                    await self.execute_stage(state, "03_vecshape", forced_gpu=0)
                    idx += 2
                    has_more = idx < len(stage_ids)
                    live_step = bool(state.get("step_by_step", True))
                    if live_step:
                        remaining = stage_ids[idx:]
                        state["pending_stages"] = remaining
                        state["waiting_stage_id"] = "03_vecshape"
                        state["status"] = "waiting_approval" if has_more else "done"
                        self.set_stage(
                            state,
                            "03_vecshape",
                            status="waiting_approval" if has_more else "done",
                            detail=("Gotowy (02 GPU1 + 03 GPU0) — zatwierdz aby przejsc dalej" if has_more else state["stages"]["03_vecshape"].get("detail", "Done")),
                        )
                        if has_more:
                            self.log(state, "03_vecshape", f"Paused after 02+03 for approval before {remaining[0]}")
                        return
                    continue

                # Dual-GPU speedup #2 (Auto Mode): pre-generate 08_anim (HY-Motion) in the background on GPU1
                # starting AFTER 04_direct3d_v3 completes (from 05_cleanup / 05b_retopo) so 1536 Marching Cubes
                # never collides with HY-Motion in Windows Commit!
                if (
                    not live_step
                    and bg_anim_task is None
                    and sid in ("05_cleanup", "05b_retopo")
                    and "08_anim" in stage_ids[idx + 1:]
                    and state["stages"].get("08_anim", {}).get("status") != "done"
                    and len(self.active_tasks) <= 1
                    and alive1
                    and not self._worker(1)["lock"].locked()
                ):
                    self.log(state, "08_anim", f"[Dual-GPU Auto] Starting HY-Motion (08_anim) in background on GPU1 alongside {sid} on GPU0!")
                    bg_anim_task = asyncio.create_task(self.execute_stage(state, "08_anim", forced_gpu=1))

                if sid == "08_anim" and bg_anim_task is not None:
                    self.log(state, "08_anim", "[Dual-GPU Auto] Waiting for background GPU1 HY-Motion animations to finish...")
                    try:
                        await bg_anim_task
                    except Exception as _bg_err:
                        self.log(state, "08_anim", f"[Auto-Recover] Background 08_anim hit error ({_bg_err}) — restarting GPU1 cleanly and resuming remaining motions...")
                        try:
                            await asyncio.to_thread(self._kill_comfyui_on_port, 1)
                            await asyncio.sleep(1.0)
                        except Exception:
                            pass
                        await self.execute_stage(state, "08_anim")
                    finally:
                        bg_anim_task = None
                else:
                    await self.execute_stage(state, sid)
                has_more = idx < len(stage_ids) - 1
                live_step = bool(state.get("step_by_step", True))
                if live_step:
                    remaining = stage_ids[idx + 1:]
                    state["pending_stages"] = remaining
                    state["waiting_stage_id"] = sid
                    state["status"] = "waiting_approval" if has_more else "done"
                    self.set_stage(
                        state,
                        sid,
                        status="waiting_approval" if has_more else "done",
                        detail=("Gotowy — zatwierdz aby przejsc dalej" if has_more else state["stages"][sid].get("detail", "Done")),
                    )
                    if has_more:
                        self.log(state, sid, f"Paused for user approval before next stage ({remaining[0]})")
                    return
                idx += 1
            if bg_anim_task is not None:
                await bg_anim_task
                bg_anim_task = None
            state["pending_stages"] = []
            state["waiting_stage_id"] = None
            state["status"] = "cancelled" if self.is_cancelled(run_id) else "done"
            self.save_run(state)
        except asyncio.CancelledError:
            if bg_anim_task is not None and not bg_anim_task.done():
                bg_anim_task.cancel()
                try:
                    await bg_anim_task
                except Exception:
                    pass
            state["status"] = "cancelled"
            self.save_run(state)
        except Exception:
            if bg_anim_task is not None and not bg_anim_task.done():
                bg_anim_task.cancel()
                try:
                    await bg_anim_task
                except Exception:
                    pass
            state["status"] = "error"
            self.save_run(state)
        finally:
            was_cancelled = self.is_cancelled(run_id)
            self.active_tasks.pop(run_id, None)
            self.active_states.pop(run_id, None)
            self.run_gpu_slot.pop(run_id, None)
            self.cancel_flags.discard(run_id)
            if was_cancelled and self.batch_queue:
                self.queue_paused = True
                self._save_queue()
            elif not self.queue_paused and self.batch_queue:
                asyncio.create_task(self.pump_queue(delay_s=2.0))

    def create_run(self, name: str, prompt: str, anim_prompt: str, vert_num: int, seed: int, selected_stages: list[str], step_by_step: bool = True, retopo_mode: str = "face_adaptive", anim_motions: list[dict[str, Any]] | None = None, pose_mode: str = "t_pose", d3d_quality: str = "1536", run_id_override: str | None = None, created_at_override: float | None = None) -> dict[str, Any]:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        slug = slugify(name or prompt[:24])
        run_id = run_id_override or f"{ts}_{slug}"
        motions = normalize_anim_motions(anim_motions, anim_prompt)
        pose_val = normalize_pose_mode(pose_mode)
        d3d_val = "1024" if str(d3d_quality).strip() == "1024" else "1536"
        stages_map = {}
        for s in STAGES:
            stages_map[s["id"]] = {
                **s,
                "enabled": s["id"] in selected_stages,
                "status": "pending" if s["id"] in selected_stages else "skipped",
                "detail": "Waiting" if s["id"] in selected_stages else "Skipped",
                "elapsed_s": None,
                "error": None,
                "artifacts": [],
            }
        state = {
            "id": run_id,
            "name": name or slug,
            "slug": slug,
            "prompt": prompt,
            "pose_mode": pose_val,
            "d3d_quality": d3d_val,
            "anim_prompt": motions[0]["prompt"],
            "anim_motions": motions,
            "vert_num": vert_num,
            "retopo_mode": retopo_mode,
            "seed": seed,
            "step_by_step": step_by_step,
            "pending_stages": list(selected_stages),
            "waiting_stage_id": None,
            "status": "queued",
            "created_at": created_at_override if created_at_override is not None else time.time(),
            "latest_artifact": None,
            "stages": stages_map,
            "logs": [],
        }
        self.save_run(state)
        return state

    async def build_motion_preview(self, run_id: str, fbx_rel_path: str, clip_name: str | None = None) -> dict[str, Any]:
        """Return (or fast-generate in ~2.5s) a textured animated character GLB for a Stage 08 motion clip."""
        state = self.load_run(run_id)
        if not state:
            raise FileNotFoundError("Run not found")
        run_dir = self._run_dir(run_id).resolve()
        fbx_path = (run_dir / fbx_rel_path).resolve()
        try:
            fbx_path.relative_to(run_dir)
        except ValueError as exc:
            raise ValueError("Invalid fbx_rel_path") from exc
        if not fbx_path.is_file():
            raise FileNotFoundError(f"Motion FBX not found: {fbx_rel_path}")

        rig_mesh = self._find_latest_mesh(state, ["07_rig"])
        if not rig_mesh:
            raise RuntimeError("Postac wymaga ukonczonego etapu 07 (Auto-Rig & Skin), aby podgladac ruch na postaci.")
        tex_ref = self._find_latest_mesh(state, ["06_texture"])

        raw_name = (clip_name or "").strip()
        if not raw_name:
            for a in state["stages"].get("08_anim", {}).get("artifacts", []):
                if a.get("rel_path") == fbx_rel_path:
                    raw_name = a.get("label") or fbx_path.stem
                    break
        clean_name = re.sub(r"\s*\(\d+(\.\d+)?s\)\s*$", "", raw_name or fbx_path.stem).strip() or fbx_path.stem
        clean_slug = slugify(clean_name)[:36] or "motion"

        # Fast path 1: If 09_export game_ready.glb already exists, is up-to-date, and includes this FBX -> instant!
        export_dir = run_dir / "09_export"
        manifest_p = export_dir / "_anims_manifest.json"
        game_glb = next((p for p in export_dir.glob("*_game_ready.glb") if p.is_file()), None) if export_dir.is_dir() else None
        if game_glb and manifest_p.is_file():
            g_mtime = game_glb.stat().st_mtime
            deps_ok = g_mtime >= fbx_path.stat().st_mtime and g_mtime >= rig_mesh.stat().st_mtime
            if tex_ref and tex_ref.stat().st_mtime > g_mtime:
                deps_ok = False
            if deps_ok:
                try:
                    entries = json.loads(manifest_p.read_text(encoding="utf-8"))
                    for item in entries:
                        if Path(item.get("path", "")).resolve() == fbx_path:
                            matched_name = re.sub(r"\s*\(\d+(\.\d+)?s\)\s*$", "", str(item.get("name") or clean_name)).strip()
                            rel = game_glb.relative_to(run_dir).as_posix()
                            return {
                                "status": "ok",
                                "url": f"/runs/{run_id}/{rel}",
                                "clip_name": matched_name or clean_name,
                                "source": "export",
                                "size_kb": round(game_glb.stat().st_size / 1024.0, 1),
                            }
                except Exception:
                    pass

        # Fast path 2: Cached Stage 08 single-motion preview GLB
        preview_dir = run_dir / "08_anim" / "_preview"
        preview_dir.mkdir(parents=True, exist_ok=True)
        out_glb = preview_dir / f"{clean_slug}_{fbx_path.stem[-12:]}.glb"
        base_cache = run_dir / "08_anim" / "_preview_base.blend"

        def _is_fresh(p: Path) -> bool:
            if not p.is_file():
                return False
            mt = p.stat().st_mtime
            for d in (fbx_path, rig_mesh, tex_ref):
                if d and d.is_file() and d.stat().st_mtime > mt:
                    return False
            return True

        if _is_fresh(out_glb):
            rel = out_glb.relative_to(run_dir).as_posix()
            return {
                "status": "ok",
                "url": f"/runs/{run_id}/{rel}",
                "clip_name": clean_name,
                "source": "cache",
                "size_kb": round(out_glb.stat().st_size / 1024.0, 1),
            }

        # Live fast retarget via headless Blender (~2-3s)
        async with self._preview_lock:
            if _is_fresh(out_glb):
                rel = out_glb.relative_to(run_dir).as_posix()
                return {
                    "status": "ok",
                    "url": f"/runs/{run_id}/{rel}",
                    "clip_name": clean_name,
                    "source": "cache",
                    "size_kb": round(out_glb.stat().st_size / 1024.0, 1),
                }
            blender_exe = self.cfg["blender"]["executable"]
            cmd = [
                blender_exe,
                "--background",
                "--python-exit-code", "1",
                "--python", str(ROOT / "scripts" / "blender_preview_retarget.py"),
                "--",
                "--rig", str(rig_mesh),
                "--base_cache", str(base_cache),
                "--fbx", str(fbx_path),
                "--clip_name", clean_name,
                "--out_glb", str(out_glb),
                "--height", "1.80",
            ]
            if tex_ref and tex_ref != rig_mesh:
                cmd.extend(["--textured_ref", str(tex_ref)])
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            out_bytes, _ = await proc.communicate()
            if proc.returncode != 0 or not out_glb.is_file():
                tail = (out_bytes.decode("utf-8", errors="replace") if out_bytes else "")[-500:]
                raise RuntimeError(f"Preview retarget failed (rc={proc.returncode}): {tail}")
            rel = out_glb.relative_to(run_dir).as_posix()
            return {
                "status": "ok",
                "url": f"/runs/{run_id}/{rel}",
                "clip_name": clean_name,
                "source": "live_retarget",
                "size_kb": round(out_glb.stat().st_size / 1024.0, 1),
            }

    async def allocate_gpu_slot(self, run_id: str) -> tuple[int | None, str | None]:
        self._prune_tasks()
        if run_id in self.active_tasks:
            return None, "Ten projekt juz jest w trakcie wykonywania."
        alive1, _ = await self.comfy_alive(1)
        max_jobs = 2 if alive1 else 1
        if len(self.active_tasks) >= max_jobs:
            msg = (
                f"Wszystkie dostepne karty GPU sa zajete ({len(self.active_tasks)}/{max_jobs})."
                if max_jobs == 2
                else "Jedno zadanie juz dziala na GPU 0 (uruchom ComfyUI GPU 1 aby uruchamiac 2 projekty naraz)."
            )
            return None, msg
        used_slots = set(self.run_gpu_slot.values())
        slot = 0 if 0 not in used_slots else 1
        return slot, None


def build_app(mgr: PipelineManager) -> web.Application:
    app = web.Application()

    async def index(_req: web.Request) -> web.StreamResponse:
        return web.FileResponse(STATIC_DIR / "index.html")

    async def api_status(_req: web.Request) -> web.Response:
        mgr._prune_tasks()
        (alive0, stats0), (alive1, stats1), gpus_list, blender_mcp_up = await asyncio.gather(
            mgr.comfy_alive(0),
            mgr.comfy_alive(1),
            asyncio.to_thread(get_gpu_telemetry),
            asyncio.to_thread(
                port_open,
                mgr.cfg["blender"].get("mcp_host", "localhost"),
                int(mgr.cfg["blender"].get("mcp_port", 9876)),
                0.25,
            ),
        )
        reg_nodes = await mgr.comfy_registered_nodes(0) if alive0 else (await mgr.comfy_registered_nodes(1) if alive1 else set())
        readiness = mgr.check_stage_readiness(alive0 or alive1, reg_nodes)
        ready_green = sum(1 for v in readiness.values() if v["level"] == "green")
        ready_yellow = sum(1 for v in readiness.values() if v["level"] == "yellow")
        ready_red = sum(1 for v in readiness.values() if v["level"] == "red")
        lato_ok = readiness.get("05b_retopo", {}).get("level") == "green"
        wfs_count = len(list(WORKFLOWS_DIR.glob("*.json"))) if WORKFLOWS_DIR.is_dir() else 0
        return web.json_response({
            "comfyui": {
                "online": alive0,
                "url": mgr._worker(0)["url"],
                "stats": stats0,
                "busy_run_id": mgr._worker(0)["busy_run_id"],
                "busy_stage_id": mgr._worker(0)["busy_stage_id"],
                "last_stage": mgr._worker(0)["last_stage"],
            },
            "comfyui_gpu1": {
                "online": alive1,
                "url": mgr._worker(1)["url"],
                "stats": stats1,
                "busy_run_id": mgr._worker(1)["busy_run_id"],
                "busy_stage_id": mgr._worker(1)["busy_stage_id"],
                "last_stage": mgr._worker(1)["last_stage"],
            },
            "dual_gpu_ready": bool(alive0 and alive1),
            "max_concurrent_jobs": 2 if alive1 else 1,
            "gpu_slots": dict(mgr.run_gpu_slot),
            "mcp": {
                "online": True,
                "http_url": f"http://{mgr.host}:{mgr.port}/mcp",
                "stdio_python": sys.executable,
                "stdio_script": str(ROOT / "mcp" / "pipeline_mcp_server.py"),
                "last_ai_event": mgr.last_ai_event,
            },
            "blender_mcp": {"online": blender_mcp_up, "port": mgr.cfg["blender"].get("mcp_port", 9876)},
            "lato2_ready": lato_ok,
            "workflows_count": wfs_count,
            "active_run_id": mgr.active_run_id,
            "active_run_ids": list(mgr.active_tasks.keys()),
            "batch_queue": mgr.queue_summary(),
            "gpus": gpus_list,
            "stages_meta": STAGES,
            "readiness": readiness,
            "readiness_summary": {
                "green": ready_green,
                "yellow": ready_yellow,
                "red": ready_red,
                "total": len(readiness),
            },
        })

    async def api_start_comfy(req: web.Request) -> web.Response:
        body = await req.json() if req.can_read_body else {}
        target = body.get("gpu", "all")
        if target in (0, "0"):
            res = await mgr.start_comfyui(0)
        elif target in (1, "1"):
            res = await mgr.start_comfyui(1)
        else:
            res = await mgr.start_all_comfyui()
        return web.json_response(res)

    async def api_start_blender(_req: web.Request) -> web.Response:
        res = mgr.start_blender()
        return web.json_response(res)

    async def api_list_runs(_req: web.Request) -> web.Response:
        return web.json_response({
            "runs": mgr.list_runs(),
            "folders": list(mgr.folders),
            "folder_assignments": dict(mgr.folder_assignments),
            "active_run_id": mgr.active_run_id,
            "active_run_ids": list(mgr.active_tasks.keys()),
        })

    async def api_list_folders(_req: web.Request) -> web.Response:
        return web.json_response(mgr.folders_payload())

    async def api_create_folder(req: web.Request) -> web.Response:
        body = await req.json() if req.can_read_body else {}
        try:
            folder = mgr.create_folder(body.get("name", ""))
            return web.json_response({"status": "ok", "folder": folder, **mgr.folders_payload()})
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400)

    async def api_rename_folder(req: web.Request) -> web.Response:
        folder_id = req.match_info["folder_id"]
        body = await req.json() if req.can_read_body else {}
        try:
            folder = mgr.rename_folder(folder_id, body.get("name", ""))
            return web.json_response({"status": "ok", "folder": folder, **mgr.folders_payload()})
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400)
        except KeyError as exc:
            return web.json_response({"error": str(exc)}, status=404)

    async def api_delete_folder(req: web.Request) -> web.Response:
        folder_id = req.match_info["folder_id"]
        try:
            res = mgr.delete_folder(folder_id)
            return web.json_response({"status": "ok", **res, **mgr.folders_payload()})
        except KeyError as exc:
            return web.json_response({"error": str(exc)}, status=404)

    async def api_move_run_folder(req: web.Request) -> web.Response:
        run_id = req.match_info["run_id"]
        body = await req.json() if req.can_read_body else {}
        try:
            res = mgr.move_run_to_folder(run_id, body.get("folder_id"))
            return web.json_response({"status": "ok", **res, **mgr.folders_payload()})
        except (FileNotFoundError, KeyError) as exc:
            return web.json_response({"error": str(exc)}, status=404)

    async def api_get_run(req: web.Request) -> web.Response:
        st = mgr.load_run(req.match_info["run_id"])
        if not st:
            return web.json_response({"error": "Run not found"}, status=404)
        return web.json_response(st)

    async def api_create_run(req: web.Request) -> web.Response:
        body = await req.json()
        prompt = (body.get("prompt") or "").strip()
        if not prompt:
            return web.json_response({"error": "Prompt is required."}, status=400)
        name = (body.get("name") or "").strip() or slugify(prompt[:24])
        anim_prompt = (body.get("anim_prompt") or "A game character walks forward calmly and stops.").strip()
        anim_motions = normalize_anim_motions(body.get("anim_motions"), anim_prompt)
        retopo_mode = (body.get("retopo_mode") or "face_adaptive").strip().lower()
        if retopo_mode not in ("face_adaptive", "lato2"):
            retopo_mode = "face_adaptive"
        pose_mode = normalize_pose_mode(body.get("pose_mode"))
        d3d_quality = "1024" if str(body.get("d3d_quality") or "1536").strip() == "1024" else "1536"
        vert_num = max(200, min(30000, int(body.get("vert_num") or 10000)))
        seed = int(body.get("seed") or 42)
        selected = body.get("stages") or [s["id"] for s in STAGES]
        ordered = [s["id"] for s in STAGES if s["id"] in selected]
        if not ordered:
            return web.json_response({"error": "Select at least one stage."}, status=400)
        slot, err = await mgr.allocate_gpu_slot("__new__")
        if err is not None:
            return web.json_response({"error": err}, status=409)
        step_by_step = bool(body.get("step_by_step", True))
        state = mgr.create_run(name, prompt, anim_motions[0]["prompt"], vert_num, seed, ordered, step_by_step=step_by_step, retopo_mode=retopo_mode, anim_motions=anim_motions, pose_mode=pose_mode, d3d_quality=d3d_quality)
        req_folder_id = body.get("folder_id")
        if req_folder_id:
            try:
                mgr.move_run_to_folder(state["id"], str(req_folder_id))
                state["folder_id"] = str(req_folder_id)
            except (FileNotFoundError, KeyError):
                pass
        mgr.active_tasks[state["id"]] = asyncio.create_task(mgr.run_pipeline(state["id"], ordered, step_by_step=step_by_step, gpu_slot=slot))
        return web.json_response(state)

    async def api_rerun_stage(req: web.Request) -> web.Response:
        run_id = req.match_info["run_id"]
        stage_id = req.match_info["stage_id"]
        slot, err = await mgr.allocate_gpu_slot(run_id)
        if err is not None:
            return web.json_response({"error": err}, status=409)
        body = await req.json() if req.can_read_body else {}
        cascade = bool(body.get("cascade", False))
        state = mgr.load_run(run_id)
        if not state:
            return web.json_response({"error": "Run not found"}, status=404)
        all_ids = [s["id"] for s in STAGES]
        if stage_id not in all_ids:
            return web.json_response({"error": "Unknown stage"}, status=400)
        if body.get("prompt"):
            state["prompt"] = str(body["prompt"]).strip()
        if isinstance(body.get("anim_motions"), list):
            motions = normalize_anim_motions(body.get("anim_motions"), body.get("anim_prompt") or state.get("anim_prompt") or "")
            state["anim_motions"] = motions
            state["anim_prompt"] = motions[0]["prompt"]
        elif body.get("anim_prompt"):
            ap = str(body["anim_prompt"]).strip()
            state["anim_prompt"] = ap
            state["anim_motions"] = normalize_anim_motions(state.get("anim_motions"), ap)
        if body.get("seed") is not None:
            state["seed"] = int(body["seed"])
        if body.get("vert_num") is not None:
            state["vert_num"] = max(200, min(30000, int(body["vert_num"])))
        if body.get("retopo_mode"):
            rm = str(body["retopo_mode"]).strip().lower()
            if rm in ("face_adaptive", "lato2"):
                state["retopo_mode"] = rm
        if body.get("pose_mode"):
            state["pose_mode"] = normalize_pose_mode(body["pose_mode"])
        if body.get("d3d_quality"):
            state["d3d_quality"] = "1024" if str(body["d3d_quality"]).strip() == "1024" else "1536"
        if body.get("step_by_step") is not None:
            state["step_by_step"] = bool(body["step_by_step"])
        mgr.save_run(state)

        if cascade:
            idx = all_ids.index(stage_id)
            targets = [sid for sid in all_ids[idx:] if state["stages"][sid].get("enabled", True)]
            step_mode = bool(state.get("step_by_step", True))
        else:
            targets = [stage_id]
            step_mode = True
        mgr.active_tasks[run_id] = asyncio.create_task(mgr.run_pipeline(run_id, targets, step_by_step=step_mode, gpu_slot=slot))
        return web.json_response({"status": "started", "run_id": run_id, "stages": targets, "gpu_slot": slot})

    async def api_approve_next(req: web.Request) -> web.Response:
        run_id = req.match_info["run_id"]
        slot, err = await mgr.allocate_gpu_slot(run_id)
        if err is not None:
            return web.json_response({"error": err}, status=409)
        body = await req.json() if req.can_read_body else {}
        state = mgr.load_run(run_id)
        if not state:
            return web.json_response({"error": "Run not found"}, status=404)
        waiting = state.get("waiting_stage_id") or body.get("stage_id")
        if waiting and waiting in state["stages"]:
            mgr.set_stage(state, waiting, status="done", detail="Zatwierdzono")
            mgr.log(state, waiting, "Approved by user")
        all_ids = [s["id"] for s in STAGES]
        pending = [
            sid for sid in (state.get("pending_stages") or [])
            if state["stages"].get(sid, {}).get("enabled", True)
            and state["stages"].get(sid, {}).get("status") not in ("done", "skipped")
        ]
        if not pending and waiting in all_ids:
            idx = all_ids.index(waiting)
            pending = [
                sid for sid in all_ids[idx + 1:]
                if state["stages"][sid].get("enabled", True)
                and state["stages"][sid].get("status") not in ("done", "skipped")
            ]
        if not pending:
            state["status"] = "done"
            state["waiting_stage_id"] = None
            mgr.save_run(state)
            return web.json_response({"status": "all_done", "run_id": run_id})
        step_mode = bool(body.get("step_by_step", state.get("step_by_step", True)))
        state["step_by_step"] = step_mode
        if body.get("d3d_quality"):
            state["d3d_quality"] = "1024" if str(body["d3d_quality"]).strip() == "1024" else "1536"
        if isinstance(body.get("anim_motions"), list):
            motions = normalize_anim_motions(body.get("anim_motions"), state.get("anim_prompt") or "")
            state["anim_motions"] = motions
            state["anim_prompt"] = motions[0]["prompt"]
        mgr.save_run(state)
        mgr.active_tasks[run_id] = asyncio.create_task(mgr.run_pipeline(run_id, pending, step_by_step=step_mode, gpu_slot=slot))
        return web.json_response({"status": "started", "run_id": run_id, "next_stage": pending[0], "remaining": pending, "gpu_slot": slot})

    async def api_blender_send(req: web.Request) -> web.Response:
        run_id = req.match_info["run_id"]
        stage_id = req.match_info["stage_id"]
        body = await req.json() if req.can_read_body else {}
        try:
            res = await asyncio.to_thread(mgr.send_artifact_to_blender, run_id, stage_id, body.get("rel_path"))
            return web.json_response(res)
        except Exception as e:
            return web.json_response({"error": str(e)}, status=500)

    async def api_blender_pull(req: web.Request) -> web.Response:
        run_id = req.match_info["run_id"]
        stage_id = req.match_info["stage_id"]
        try:
            res = await asyncio.to_thread(mgr.pull_from_blender_to_stage, run_id, stage_id)
            return web.json_response(res)
        except Exception as e:
            return web.json_response({"error": str(e)}, status=500)

    async def api_set_mode(req: web.Request) -> web.Response:
        run_id = req.match_info["run_id"]
        body = await req.json()
        step_mode = bool(body.get("step_by_step", True))
        if run_id in mgr.active_states:
            st_live = mgr.active_states[run_id]
            st_live["step_by_step"] = step_mode
            mgr.log(st_live, "mode", f"Switched live mode -> {'step-by-step' if step_mode else 'full-auto'}")
            mgr.save_run(st_live)
            return web.json_response({"status": "ok", "step_by_step": step_mode, "live": True})
        state = mgr.load_run(run_id)
        if not state:
            return web.json_response({"error": "Run not found"}, status=404)
        state["step_by_step"] = step_mode
        mgr.save_run(state)
        return web.json_response({"status": "ok", "step_by_step": step_mode, "live": False})

    async def api_update_motions(req: web.Request) -> web.Response:
        run_id = req.match_info["run_id"]
        body = await req.json()
        raw_motions = body.get("anim_motions")
        state = mgr.active_states.get(run_id) or mgr.load_run(run_id)
        if not state:
            return web.json_response({"error": "Run not found"}, status=404)
        motions = normalize_anim_motions(raw_motions, state.get("anim_prompt") or "")
        state["anim_motions"] = motions
        state["anim_prompt"] = motions[0]["prompt"]
        mgr.save_run(state)
        return web.json_response({"status": "ok", "anim_motions": motions})

    async def api_update_run(req: web.Request) -> web.Response:
        run_id = req.match_info["run_id"]
        body = await req.json()
        state = mgr.active_states.get(run_id) or mgr.load_run(run_id)
        if not state:
            return web.json_response({"error": "Run not found"}, status=404)
        changed = []
        if body.get("name") is not None:
            nm = str(body["name"]).strip()
            if nm:
                state["name"] = nm
                changed.append("name")
        if body.get("prompt") is not None:
            pr = str(body["prompt"]).strip()
            if pr:
                state["prompt"] = pr
                changed.append("prompt")
        if body.get("pose_mode"):
            state["pose_mode"] = normalize_pose_mode(body["pose_mode"])
            changed.append("pose_mode")
        if body.get("d3d_quality"):
            state["d3d_quality"] = "1024" if str(body["d3d_quality"]).strip() == "1024" else "1536"
            changed.append("d3d_quality")
        if body.get("retopo_mode"):
            rm = str(body["retopo_mode"]).strip().lower()
            if rm in ("face_adaptive", "lato2"):
                state["retopo_mode"] = rm
                changed.append("retopo_mode")
        if body.get("vert_num") is not None:
            state["vert_num"] = max(200, min(30000, int(body["vert_num"])))
            changed.append("vert_num")
        if body.get("seed") is not None:
            state["seed"] = int(body["seed"])
            changed.append("seed")
        if isinstance(body.get("anim_motions"), list):
            motions = normalize_anim_motions(body["anim_motions"], state.get("anim_prompt") or "")
            state["anim_motions"] = motions
            state["anim_prompt"] = motions[0]["prompt"]
            changed.append("anim_motions")
        elif body.get("anim_prompt") is not None:
            ap = str(body["anim_prompt"]).strip()
            if ap:
                state["anim_prompt"] = ap
                state["anim_motions"] = normalize_anim_motions(state.get("anim_motions"), ap)
                changed.append("anim_prompt")
        if body.get("step_by_step") is not None:
            state["step_by_step"] = bool(body["step_by_step"])
            changed.append("step_by_step")
        actor = str(body.get("actor") or "UI")
        if changed:
            mgr.log(state, "collab", f"[{actor}] Updated {', '.join(changed)}")
            mgr.save_run(state)
        return web.json_response({"status": "ok", "changed": changed, "run": state})

    async def api_ui_focus(req: web.Request) -> web.Response:
        body = await req.json()
        evt = {
            "run_id": body.get("run_id"),
            "stage_id": body.get("stage_id"),
            "note": str(body.get("note") or "").strip(),
            "actor": str(body.get("actor") or "AI (MCP)"),
            "ts": time.time(),
        }
        mgr.last_ai_event = evt
        mgr.broadcast("ui_focus", evt)
        return web.json_response({"status": "ok", **evt})

    async def api_cancel(req: web.Request) -> web.Response:
        mgr._prune_tasks()
        body = await req.json() if req.can_read_body else {}
        target_id = body.get("run_id")
        if target_id and target_id in mgr.active_tasks:
            mgr.cancel_flags.add(target_id)
            return web.json_response({"status": "cancelling", "run_id": target_id})
        if mgr.active_tasks:
            for rid in list(mgr.active_tasks.keys()):
                mgr.cancel_flags.add(rid)
            return web.json_response({"status": "cancelling", "run_ids": list(mgr.active_tasks.keys())})
        return web.json_response({"status": "idle"})

    async def api_events(req: web.Request) -> web.StreamResponse:
        resp = web.StreamResponse(
            status=200,
            headers={
                "Content-Type": "text/event-stream",
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            },
        )
        await resp.prepare(req)
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        mgr.subscribers.add(q)
        try:
            await resp.write(b"event: hello\ndata: {\"ok\":true}\n\n")
            while True:
                try:
                    payload = await asyncio.wait_for(q.get(), timeout=15.0)
                    await resp.write(f"data: {payload}\n\n".encode("utf-8"))
                except asyncio.TimeoutError:
                    await resp.write(b": keepalive\n\n")
        except (asyncio.CancelledError, ConnectionResetError):
            pass
        finally:
            mgr.subscribers.discard(q)
        return resp

    async def api_retarget_preview(req: web.Request) -> web.Response:
        run_id = req.match_info["run_id"]
        body = await req.json() if req.can_read_body else {}
        fbx_rel_path = str(body.get("fbx_rel_path") or "").strip()
        clip_name = body.get("clip_name")
        if not fbx_rel_path:
            return web.json_response({"error": "fbx_rel_path is required"}, status=400)
        try:
            res = await mgr.build_motion_preview(run_id, fbx_rel_path, clip_name)
            return web.json_response(res)
        except Exception as e:
            return web.json_response({"error": str(e)}, status=400)

    async def api_queue_get(_req: web.Request) -> web.Response:
        return web.json_response(mgr.queue_summary())

    async def api_queue_enqueue(req: web.Request) -> web.Response:
        body = await req.json()
        specs = body.get("runs") if isinstance(body, dict) and isinstance(body.get("runs"), list) else ([body] if isinstance(body, dict) else [])
        if not specs:
            return web.json_response({"error": "Provide 'runs' list with at least one unit spec."}, status=400)
        start_now = bool(body.get("start_now", True)) if isinstance(body, dict) else True
        created = await mgr.enqueue_batch(specs, start_now=start_now)
        return web.json_response({
            "status": "enqueued",
            "count": len(created),
            "run_ids": [r["id"] for r in created],
            "queue": mgr.queue_summary(),
        })

    async def api_queue_pause(_req: web.Request) -> web.Response:
        mgr.queue_paused = True
        mgr._save_queue()
        return web.json_response({"status": "paused", "queue": mgr.queue_summary()})

    async def api_queue_resume(_req: web.Request) -> web.Response:
        mgr.queue_paused = False
        mgr._save_queue()
        started = await mgr.pump_queue(delay_s=0.1)
        return web.json_response({"status": "resumed", "started_run_id": started, "queue": mgr.queue_summary()})

    async def api_queue_clear(_req: web.Request) -> web.Response:
        cleared = await mgr.clear_queue()
        return web.json_response({"status": "cleared", "cleared": cleared, "queue": mgr.queue_summary()})

    async def _on_startup(_app: web.Application) -> None:
        if not mgr.queue_paused and mgr.batch_queue:
            asyncio.create_task(mgr.pump_queue(delay_s=3.0))

    app.on_startup.append(_on_startup)

    app.router.add_get("/", index)
    app.router.add_get("/api/status", api_status)
    app.router.add_get("/api/queue", api_queue_get)
    app.router.add_post("/api/queue/enqueue", api_queue_enqueue)
    app.router.add_post("/api/queue/pause", api_queue_pause)
    app.router.add_post("/api/queue/resume", api_queue_resume)
    app.router.add_post("/api/queue/clear", api_queue_clear)
    app.router.add_post("/api/comfy/start", api_start_comfy)
    app.router.add_post("/api/blender/start", api_start_blender)
    app.router.add_get("/api/runs", api_list_runs)
    app.router.add_get("/api/folders", api_list_folders)
    app.router.add_post("/api/folders", api_create_folder)
    app.router.add_patch("/api/folders/{folder_id}", api_rename_folder)
    app.router.add_post("/api/folders/{folder_id}/rename", api_rename_folder)
    app.router.add_delete("/api/folders/{folder_id}", api_delete_folder)
    app.router.add_get("/api/runs/{run_id}", api_get_run)
    app.router.add_post("/api/runs", api_create_run)
    app.router.add_post("/api/runs/{run_id}/folder", api_move_run_folder)
    app.router.add_post("/api/runs/{run_id}/approve", api_approve_next)
    app.router.add_post("/api/runs/{run_id}/mode", api_set_mode)
    app.router.add_post("/api/runs/{run_id}/motions", api_update_motions)
    app.router.add_post("/api/runs/{run_id}/update", api_update_run)
    app.router.add_post("/api/runs/{run_id}/retarget-preview", api_retarget_preview)
    app.router.add_post("/api/ui/focus", api_ui_focus)
    app.router.add_post("/api/runs/{run_id}/stages/{stage_id}/run", api_rerun_stage)
    app.router.add_post("/api/runs/{run_id}/stages/{stage_id}/blender-send", api_blender_send)
    app.router.add_post("/api/runs/{run_id}/stages/{stage_id}/blender-pull", api_blender_pull)
    app.router.add_post("/api/cancel", api_cancel)
    app.router.add_get("/api/events", api_events)
    try:
        runner_dir = str(Path(__file__).resolve().parent)
        if runner_dir not in sys.path:
            sys.path.insert(0, runner_dir)
        from mcp_http import mount_mcp_http
        mount_mcp_http(app, mgr)
    except Exception as exc:
        print(f"[Pipeline Studio] Warning: MCP HTTP endpoint failed to mount: {exc}", flush=True)
    app.router.add_static("/static", STATIC_DIR, show_index=False)
    app.router.add_static("/runs", RUNS_DIR, show_index=False)
    if THREE_LIB_DIR.is_dir():
        app.router.add_static("/vendor/three", THREE_LIB_DIR, show_index=False)
    # Optional user-configured game engine asset mount (disabled unless configured in pipeline_config.json)
    _cfg_gp = mgr.cfg.get("game_engine", {}).get("project_path")
    game_proj = Path(_cfg_gp) if _cfg_gp else Path("__unconfigured__")
    game_tex_dir = game_proj / "Assets" / "Resources" / "Textures"
    game_oldhouse_dir = game_proj / "Assets" / "Resources" / "BuildingTextures" / "OldHouse"
    if game_tex_dir.is_dir():
        app.router.add_static("/game-assets/textures", game_tex_dir, show_index=False)
    if game_oldhouse_dir.is_dir():
        app.router.add_static("/game-assets/oldhouse", game_oldhouse_dir, show_index=False)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Local 3D Character Pipeline Studio Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    mgr = PipelineManager()
    mgr.host = args.host
    mgr.port = args.port
    app = build_app(mgr)
    print(f"[Pipeline Studio] Listening on http://{args.host}:{args.port} (MCP Streamable HTTP: http://{args.host}:{args.port}/mcp)", flush=True)
    web.run_app(app, host=args.host, port=args.port, print=None)


if __name__ == "__main__":
    main()
