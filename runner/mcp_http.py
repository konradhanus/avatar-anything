"""Built-in Streamable HTTP MCP Server (http://127.0.0.1:8765/mcp) for 3D Character Pipeline Studio.

Allows ANY AI client supporting MCP Streamable HTTP (Antigravity, Cursor, Windsurf,
Claude Code, VS Code, custom agents) to collaborate live with the user on the exact same
Studio session, runs, Dual-GPU workers (GPU0 :8189 + GPU1 :8190), and Blender MCP.

Every action taken by an AI updates the shared state and broadcasts SSE events so the
user's open Studio UI reflects changes in real time (and vice versa).
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from pathlib import Path
from typing import Any

import aiohttp
from aiohttp import web

PROTOCOL_VERSION = "2025-03-26"
SERVER_INFO = {
    "name": "3d-character-pipeline-studio",
    "version": "2.0.0",
}

ALL_STAGE_IDS = [
    "01_concept",
    "02_turnaround",
    "03_vecshape",
    "04_direct3d_v3",
    "05_cleanup",
    "05b_retopo",
    "06_texture",
    "07_rig",
    "08_anim",
    "09_export",
]

TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "name": "pipeline_status",
        "description": (
            "Return live Dual-GPU status of 3D Character Pipeline Studio: ComfyUI GPU0 (:8189), "
            "ComfyUI GPU1 (:8190), GPU VRAM/utilization/temp, active runs, Blender MCP, and 10-stage readiness."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "pipeline_start_workers",
        "description": "Start ComfyUI GPU0, GPU1, both ('all'), and/or Blender MCP so Dual-GPU generation is online.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "gpu": {
                    "type": "string",
                    "enum": ["all", "0", "1", "none"],
                    "default": "all",
                    "description": "Which ComfyUI GPU worker(s) to start.",
                },
                "start_blender": {
                    "type": "boolean",
                    "default": False,
                    "description": "Also launch Blender 4.2.",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_list_runs",
        "description": "List all saved and active 3D character projects with pose_mode, d3d_quality, status, and stage progress.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "pipeline_get_run",
        "description": (
            "Get full details of a character run including stages, errors, logs, and every generated artifact's "
            "absolute local file path (abs_path) and preview URL."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID (e.g. '20261219_232907_dziewczyna')."},
                "include_logs": {"type": "boolean", "default": True},
            },
            "required": ["run_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_create_run",
        "description": (
            "Create and immediately start a new 3D character generation project. "
            "Supports running up to 2 projects concurrently on Dual-GPU (GPU0 + GPU1) and syncs live to the user's UI."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Detailed character description (English works best for Qwen/UltraTex)."},
                "name": {"type": "string", "description": "Short project display name (e.g. 'hussar_01')."},
                "pose_mode": {"type": "string", "enum": ["t_pose", "a_pose_wide"], "default": "t_pose"},
                "d3d_quality": {
                    "type": "string",
                    "enum": ["1024", "1536"],
                    "default": "1024",
                    "description": "'1024' = fast ~3 min Direct3D-V3; '1536' = hero maximum detail.",
                },
                "retopo_mode": {"type": "string", "enum": ["face_adaptive", "lato2"], "default": "face_adaptive"},
                "vert_num": {"type": "integer", "default": 10000, "minimum": 500, "maximum": 30000},
                "seed": {"type": "integer", "default": 42},
                "step_by_step": {
                    "type": "boolean",
                    "default": True,
                    "description": "True = pause after each stage for human/AI review; False = full auto (runs HY-Motion in background on GPU1).",
                },
                "stages": {
                    "type": "array",
                    "items": {"type": "string", "enum": ALL_STAGE_IDS},
                    "description": "Subset of stages to enable (defaults to all 10 stages).",
                },
                "anim_motions": {
                    "type": "array",
                    "description": "List of HY-Motion animations [{name, prompt, duration}].",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "prompt": {"type": "string"},
                            "duration": {"type": "number", "default": 3.0},
                        },
                        "required": ["prompt"],
                    },
                },
                "focus_ui": {"type": "boolean", "default": True, "description": "Auto-focus this new project in the user's UI."},
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_update_run",
        "description": (
            "Collaboratively edit an existing project's prompt, name, pose_mode, d3d_quality, retopo_mode, "
            "vert_num, seed, anim_motions, or step_by_step mode. Reflects live in the user's Studio UI."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "name": {"type": "string"},
                "prompt": {"type": "string"},
                "pose_mode": {"type": "string", "enum": ["t_pose", "a_pose_wide"]},
                "d3d_quality": {"type": "string", "enum": ["1024", "1536"]},
                "retopo_mode": {"type": "string", "enum": ["face_adaptive", "lato2"]},
                "vert_num": {"type": "integer", "minimum": 500, "maximum": 30000},
                "seed": {"type": "integer"},
                "step_by_step": {"type": "boolean"},
                "anim_motions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "prompt": {"type": "string"},
                            "duration": {"type": "number"},
                        },
                        "required": ["prompt"],
                    },
                },
            },
            "required": ["run_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_approve_next",
        "description": (
            "Approve the currently paused stage and continue to the next stage "
            "(note: after 01_concept, 02_turnaround + 03_vecshape automatically launch in parallel on GPU0 + GPU1!)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "auto": {"type": "boolean", "default": False, "description": "True = finish remaining stages without pausing."},
                "d3d_quality": {"type": "string", "enum": ["1024", "1536"]},
            },
            "required": ["run_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_rerun_stage",
        "description": (
            "Run or retry a specific stage on an existing project (optionally cascading to downstream stages), "
            "with optional overrides for seed, prompt, pose_mode, d3d_quality, vert_num, retopo_mode, or anim_motions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "stage_id": {"type": "string", "enum": ALL_STAGE_IDS},
                "cascade": {"type": "boolean", "default": False},
                "step_by_step": {"type": "boolean", "default": True},
                "seed": {"type": "integer"},
                "prompt": {"type": "string"},
                "pose_mode": {"type": "string", "enum": ["t_pose", "a_pose_wide"]},
                "d3d_quality": {"type": "string", "enum": ["1024", "1536"]},
                "retopo_mode": {"type": "string", "enum": ["face_adaptive", "lato2"]},
                "vert_num": {"type": "integer"},
                "anim_prompt": {"type": "string"},
                "anim_motions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "prompt": {"type": "string"},
                            "duration": {"type": "number"},
                        },
                        "required": ["prompt"],
                    },
                },
            },
            "required": ["run_id", "stage_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_set_mode",
        "description": "Switch a running or paused project between step-by-step approval (True) and full automation (False).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "step_by_step": {"type": "boolean"},
            },
            "required": ["run_id", "step_by_step"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_cancel_run",
        "description": "Cancel a specific running project by run_id, or cancel all active runs if run_id is omitted.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "Optional specific run_id to cancel."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_watch_until_event",
        "description": (
            "Wait until a running project pauses for approval, errors, completes, or timeout expires. "
            "Automatically attaches GPU0 + GPU1 ComfyUI crash logs if an error occurs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "timeout_seconds": {"type": "integer", "default": 300, "minimum": 5, "maximum": 1800},
                "poll_interval": {"type": "number", "default": 2.5},
            },
            "required": ["run_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_tail_logs",
        "description": "Read latest execution logs for a project and/or ComfyUI GPU0 & GPU1 console logs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "default": ""},
                "run_lines": {"type": "integer", "default": 40},
                "comfy_lines": {"type": "integer", "default": 60},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_get_workflow",
        "description": "Read a ComfyUI API workflow JSON from workflows_api/ (e.g. '04_direct3d_v3_multiview.json').",
        "inputSchema": {
            "type": "object",
            "properties": {"workflow_name": {"type": "string"}},
            "required": ["workflow_name"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_patch_workflow",
        "description": "Hot-patch node inputs in workflows_api/<workflow_name> with live ComfyUI /object_info validation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "workflow_name": {"type": "string"},
                "node_id": {"type": "string"},
                "inputs_patch": {"type": "object"},
            },
            "required": ["workflow_name", "node_id", "inputs_patch"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_blender_roundtrip",
        "description": "Send a stage's 3D model to Blender ('send') or pull edited mesh back from Blender MCP ('pull').",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["send", "pull"]},
                "run_id": {"type": "string"},
                "stage_id": {"type": "string", "enum": ALL_STAGE_IDS},
                "rel_path": {"type": "string", "description": "Optional specific artifact rel_path when sending."},
            },
            "required": ["action", "run_id", "stage_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pipeline_ui_focus",
        "description": (
            "Focus a specific project and stage in the user's open Studio window and optionally display a live "
            "collaboration message banner (ideal when working together with the user in the UI)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "stage_id": {"type": "string", "enum": ALL_STAGE_IDS},
                "note": {"type": "string", "description": "Short message shown in the Studio UI collaboration toast/banner."},
                "actor": {"type": "string", "default": "AI (MCP)"},
            },
            "additionalProperties": False,
        },
    },
]


def _tail_file(path: Path, lines: int) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(content[-max(1, lines):])
    except OSError as exc:
        return f"<unable to read {path}: {exc}>"


def _collect_comfy_log_tails(root: Path, lines: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, fn in (("gpu0", "comfyui_api_gpu0.log"), ("gpu1", "comfyui_api_gpu1.log"), ("legacy", "comfyui_api.log")):
        p = root / fn
        if p.is_file():
            out[key] = {"path": str(p), "tail": _tail_file(p, lines)}
    return out


def _enrich_run_artifacts(mgr: Any, state: dict[str, Any]) -> dict[str, Any]:
    run_dir = mgr._run_dir(state["id"])
    enriched = json.loads(json.dumps(state))
    for st in enriched.get("stages", {}).values():
        for art in st.get("artifacts", []):
            art["abs_path"] = str((run_dir / art["rel_path"]).resolve())
            art["full_url"] = f"http://{mgr.host}:{mgr.port}{art['url']}"
    return enriched


def _emit_ai_activity(mgr: Any, tool: str, summary: str, run_id: str | None = None, stage_id: str | None = None, focus: bool = False) -> None:
    evt = {
        "tool": tool,
        "summary": summary,
        "run_id": run_id,
        "stage_id": stage_id,
        "actor": "AI (MCP)",
        "ts": time.time(),
    }
    mgr.last_ai_event = evt
    mgr.broadcast("ai_activity", evt)
    if focus and run_id:
        mgr.broadcast("ui_focus", {
            "run_id": run_id,
            "stage_id": stage_id,
            "note": summary,
            "actor": "AI (MCP)",
            "ts": evt["ts"],
        })


async def _call_tool(mgr: Any, name: str, args: dict[str, Any]) -> dict[str, Any]:
    from server import (
        ROOT,
        STAGES,
        WORKFLOWS_DIR,
        get_gpu_telemetry,
        normalize_anim_motions,
        normalize_pose_mode,
        port_open,
        slugify,
    )

    args = args or {}

    if name == "pipeline_status":
        mgr._prune_tasks()
        (alive0, stats0), (alive1, stats1) = await asyncio.gather(mgr.comfy_alive(0), mgr.comfy_alive(1))
        reg_nodes = await mgr.comfy_registered_nodes(0) if alive0 else (await mgr.comfy_registered_nodes(1) if alive1 else set())
        readiness = mgr.check_stage_readiness(alive0 or alive1, reg_nodes)
        blender_up = port_open(mgr.cfg["blender"].get("mcp_host", "localhost"), int(mgr.cfg["blender"].get("mcp_port", 9876)))
        return {
            "studio_url": f"http://{mgr.host}:{mgr.port}",
            "mcp_http_url": f"http://{mgr.host}:{mgr.port}/mcp",
            "dual_gpu_ready": bool(alive0 and alive1),
            "max_concurrent_jobs": 2 if alive1 else 1,
            "active_run_ids": list(mgr.active_tasks.keys()),
            "gpu_slots": dict(mgr.run_gpu_slot),
            "comfyui_gpu0": {
                "online": alive0,
                "url": mgr._worker(0)["url"],
                "busy_run_id": mgr._worker(0)["busy_run_id"],
                "busy_stage_id": mgr._worker(0)["busy_stage_id"],
                "last_stage": mgr._worker(0)["last_stage"],
            },
            "comfyui_gpu1": {
                "online": alive1,
                "url": mgr._worker(1)["url"],
                "busy_run_id": mgr._worker(1)["busy_run_id"],
                "busy_stage_id": mgr._worker(1)["busy_stage_id"],
                "last_stage": mgr._worker(1)["last_stage"],
            },
            "blender_mcp": {"online": blender_up, "port": mgr.cfg["blender"].get("mcp_port", 9876)},
            "gpus": get_gpu_telemetry(),
            "readiness": readiness,
        }

    if name == "pipeline_start_workers":
        gpu_sel = str(args.get("gpu") or "all").lower()
        res: dict[str, Any] = {}
        if gpu_sel == "all":
            res["comfyui"] = await mgr.start_all_comfyui()
        elif gpu_sel == "0":
            res["comfyui"] = await mgr.start_comfyui(0)
        elif gpu_sel == "1":
            res["comfyui"] = await mgr.start_comfyui(1)
        if args.get("start_blender"):
            res["blender"] = mgr.start_blender()
        _emit_ai_activity(mgr, name, f"AI uruchomiło workery (gpu={gpu_sel})")
        return res

    if name == "pipeline_list_runs":
        mgr._prune_tasks()
        compact = []
        for r in mgr.list_runs():
            stages_summary = {
                sid: {"status": st.get("status"), "detail": st.get("detail"), "artifacts": len(st.get("artifacts", []))}
                for sid, st in r.get("stages", {}).items()
                if st.get("status") != "pending"
            }
            compact.append({
                "id": r["id"],
                "name": r.get("name"),
                "prompt": r.get("prompt"),
                "pose_mode": r.get("pose_mode", "t_pose"),
                "d3d_quality": r.get("d3d_quality", "1536"),
                "status": r.get("status"),
                "step_by_step": r.get("step_by_step"),
                "waiting_stage_id": r.get("waiting_stage_id"),
                "gpu_slot": mgr.run_gpu_slot.get(r["id"]),
                "stages": stages_summary,
            })
        return {"active_run_ids": list(mgr.active_tasks.keys()), "runs": compact}

    if name == "pipeline_get_run":
        rid = str(args["run_id"])
        st = mgr.active_states.get(rid) or mgr.load_run(rid)
        if not st:
            raise FileNotFoundError(f"Run not found: {rid}")
        enriched = _enrich_run_artifacts(mgr, st)
        if args.get("include_logs") is False:
            enriched.pop("logs", None)
        return enriched

    if name == "pipeline_create_run":
        prompt = str(args.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("prompt is required")
        name_val = str(args.get("name") or "").strip() or slugify(prompt[:24])
        anim_motions = normalize_anim_motions(args.get("anim_motions"), "A game character walks forward calmly and stops.")
        retopo_mode = str(args.get("retopo_mode") or "face_adaptive").strip().lower()
        if retopo_mode not in ("face_adaptive", "lato2"):
            retopo_mode = "face_adaptive"
        pose_mode = normalize_pose_mode(args.get("pose_mode"))
        d3d_quality = "1024" if str(args.get("d3d_quality") or "1024").strip() == "1024" else "1536"
        vert_num = max(200, min(30000, int(args.get("vert_num") or 10000)))
        seed = int(args.get("seed") or 42)
        selected = args.get("stages") or [s["id"] for s in STAGES]
        ordered = [s["id"] for s in STAGES if s["id"] in selected]
        if not ordered:
            raise ValueError("Select at least one valid stage")
        slot, err = await mgr.allocate_gpu_slot("__new__")
        if err is not None:
            raise RuntimeError(err)
        step_by_step = bool(args.get("step_by_step", True))
        state = mgr.create_run(
            name_val,
            prompt,
            anim_motions[0]["prompt"],
            vert_num,
            seed,
            ordered,
            step_by_step=step_by_step,
            retopo_mode=retopo_mode,
            anim_motions=anim_motions,
            pose_mode=pose_mode,
            d3d_quality=d3d_quality,
        )
        mgr.log(state, "collab", f"[AI (MCP)] Created and started project '{name_val}' on GPU{slot} (pose={pose_mode}, d3d={d3d_quality})")
        mgr.active_tasks[state["id"]] = asyncio.create_task(
            mgr.run_pipeline(state["id"], ordered, step_by_step=step_by_step, gpu_slot=slot)
        )
        _emit_ai_activity(
            mgr,
            name,
            f"AI utworzyło projekt '{name_val}' (GPU{slot}, {pose_mode}, D3D {d3d_quality})",
            run_id=state["id"],
            stage_id=ordered[0],
            focus=bool(args.get("focus_ui", True)),
        )
        return {"status": "started", "run_id": state["id"], "gpu_slot": slot, "stages": ordered, "run": _enrich_run_artifacts(mgr, state)}

    if name == "pipeline_update_run":
        rid = str(args["run_id"])
        state = mgr.active_states.get(rid) or mgr.load_run(rid)
        if not state:
            raise FileNotFoundError(f"Run not found: {rid}")
        changed = []
        if args.get("name"):
            state["name"] = str(args["name"]).strip()
            changed.append("name")
        if args.get("prompt"):
            state["prompt"] = str(args["prompt"]).strip()
            changed.append("prompt")
        if args.get("pose_mode"):
            state["pose_mode"] = normalize_pose_mode(args["pose_mode"])
            changed.append("pose_mode")
        if args.get("d3d_quality"):
            state["d3d_quality"] = "1024" if str(args["d3d_quality"]).strip() == "1024" else "1536"
            changed.append("d3d_quality")
        if args.get("retopo_mode") in ("face_adaptive", "lato2"):
            state["retopo_mode"] = args["retopo_mode"]
            changed.append("retopo_mode")
        if args.get("vert_num") is not None:
            state["vert_num"] = max(200, min(30000, int(args["vert_num"])))
            changed.append("vert_num")
        if args.get("seed") is not None:
            state["seed"] = int(args["seed"])
            changed.append("seed")
        if isinstance(args.get("anim_motions"), list):
            motions = normalize_anim_motions(args["anim_motions"], state.get("anim_prompt") or "")
            state["anim_motions"] = motions
            state["anim_prompt"] = motions[0]["prompt"]
            changed.append("anim_motions")
        if args.get("step_by_step") is not None:
            state["step_by_step"] = bool(args["step_by_step"])
            changed.append("step_by_step")
        if changed:
            mgr.log(state, "collab", f"[AI (MCP)] Updated {', '.join(changed)}")
            mgr.save_run(state)
            _emit_ai_activity(mgr, name, f"AI zaktualizowało {state['name']}: {', '.join(changed)}", run_id=rid)
        return {"status": "ok", "run_id": rid, "changed": changed}

    if name == "pipeline_approve_next":
        rid = str(args["run_id"])
        slot, err = await mgr.allocate_gpu_slot(rid)
        if err is not None:
            raise RuntimeError(err)
        state = mgr.load_run(rid)
        if not state:
            raise FileNotFoundError(f"Run not found: {rid}")
        waiting = state.get("waiting_stage_id")
        if waiting and waiting in state["stages"]:
            mgr.set_stage(state, waiting, status="done", detail="Zatwierdzono (AI MCP)")
            mgr.log(state, waiting, "Approved by AI (MCP)")
        all_ids = [s["id"] for s in STAGES]
        pending = list(state.get("pending_stages") or [])
        if not pending and waiting in all_ids:
            idx = all_ids.index(waiting)
            pending = [sid for sid in all_ids[idx + 1:] if state["stages"][sid].get("enabled", True)]
        if not pending:
            state["status"] = "done"
            state["waiting_stage_id"] = None
            mgr.save_run(state)
            return {"status": "all_done", "run_id": rid}
        step_mode = not bool(args.get("auto", False))
        state["step_by_step"] = step_mode
        if args.get("d3d_quality"):
            state["d3d_quality"] = "1024" if str(args["d3d_quality"]).strip() == "1024" else "1536"
        mgr.save_run(state)
        mgr.active_tasks[rid] = asyncio.create_task(mgr.run_pipeline(rid, pending, step_by_step=step_mode, gpu_slot=slot))
        _emit_ai_activity(
            mgr,
            name,
            f"AI zatwierdziło etap {waiting or ''} -> dalej {pending[0]} (GPU{slot})",
            run_id=rid,
            stage_id=pending[0],
        )
        return {"status": "started", "run_id": rid, "next_stage": pending[0], "remaining": pending, "gpu_slot": slot}

    if name == "pipeline_rerun_stage":
        rid = str(args["run_id"])
        stage_id = str(args["stage_id"])
        slot, err = await mgr.allocate_gpu_slot(rid)
        if err is not None:
            raise RuntimeError(err)
        state = mgr.load_run(rid)
        if not state:
            raise FileNotFoundError(f"Run not found: {rid}")
        all_ids = [s["id"] for s in STAGES]
        if stage_id not in all_ids:
            raise ValueError(f"Unknown stage_id: {stage_id}")
        if args.get("prompt"):
            state["prompt"] = str(args["prompt"]).strip()
        if isinstance(args.get("anim_motions"), list):
            motions = normalize_anim_motions(args["anim_motions"], args.get("anim_prompt") or state.get("anim_prompt") or "")
            state["anim_motions"] = motions
            state["anim_prompt"] = motions[0]["prompt"]
        elif args.get("anim_prompt"):
            ap = str(args["anim_prompt"]).strip()
            state["anim_prompt"] = ap
            state["anim_motions"] = normalize_anim_motions(state.get("anim_motions"), ap)
        if args.get("seed") is not None:
            state["seed"] = int(args["seed"])
        if args.get("vert_num") is not None:
            state["vert_num"] = max(200, min(30000, int(args["vert_num"])))
        if args.get("retopo_mode") in ("face_adaptive", "lato2"):
            state["retopo_mode"] = args["retopo_mode"]
        if args.get("pose_mode"):
            state["pose_mode"] = normalize_pose_mode(args["pose_mode"])
        if args.get("d3d_quality"):
            state["d3d_quality"] = "1024" if str(args["d3d_quality"]).strip() == "1024" else "1536"
        if args.get("step_by_step") is not None:
            state["step_by_step"] = bool(args["step_by_step"])
        mgr.save_run(state)

        cascade = bool(args.get("cascade", False))
        if cascade:
            idx = all_ids.index(stage_id)
            targets = [sid for sid in all_ids[idx:] if state["stages"][sid].get("enabled", True)]
            step_mode = bool(state.get("step_by_step", True))
        else:
            targets = [stage_id]
            step_mode = True
        mgr.active_tasks[rid] = asyncio.create_task(mgr.run_pipeline(rid, targets, step_by_step=step_mode, gpu_slot=slot))
        _emit_ai_activity(mgr, name, f"AI uruchomiło etap {stage_id} dla {state['name']} (GPU{slot})", run_id=rid, stage_id=stage_id)
        return {"status": "started", "run_id": rid, "stages": targets, "gpu_slot": slot}

    if name == "pipeline_set_mode":
        rid = str(args["run_id"])
        step_mode = bool(args["step_by_step"])
        state = mgr.active_states.get(rid) or mgr.load_run(rid)
        if not state:
            raise FileNotFoundError(f"Run not found: {rid}")
        state["step_by_step"] = step_mode
        mgr.log(state, "mode", f"[AI (MCP)] Switched mode -> {'step-by-step' if step_mode else 'full-auto'}")
        mgr.save_run(state)
        return {"status": "ok", "run_id": rid, "step_by_step": step_mode}

    if name == "pipeline_cancel_run":
        mgr._prune_tasks()
        target_id = args.get("run_id")
        if target_id and target_id in mgr.active_tasks:
            mgr.cancel_flags.add(target_id)
            _emit_ai_activity(mgr, name, f"AI zatrzymało projekt {target_id}", run_id=target_id)
            return {"status": "cancelling", "run_id": target_id}
        if not target_id and mgr.active_tasks:
            rids = list(mgr.active_tasks.keys())
            for rid in rids:
                mgr.cancel_flags.add(rid)
            _emit_ai_activity(mgr, name, f"AI zatrzymało aktywne projekty ({len(rids)})")
            return {"status": "cancelling", "run_ids": rids}
        return {"status": "idle"}

    if name == "pipeline_watch_until_event":
        rid = str(args["run_id"])
        timeout_s = max(5, min(int(args.get("timeout_seconds") or 300), 1800))
        poll_s = max(1.0, float(args.get("poll_interval") or 2.5))
        deadline = time.time() + timeout_s
        last_snapshot: dict[str, str] = {}
        events: list[str] = []
        while time.time() < deadline:
            run = mgr.active_states.get(rid) or mgr.load_run(rid)
            if not run:
                raise FileNotFoundError(f"Run not found: {rid}")
            status = run.get("status")
            for sid, st in run.get("stages", {}).items():
                sig = f"{st.get('status')}:{st.get('detail')}"
                if last_snapshot.get(sid) != sig:
                    last_snapshot[sid] = sig
                    events.append(f"{sid} -> {sig}")
            if status in ("error", "waiting_approval", "done", "cancelled"):
                run_dir = mgr._run_dir(rid)
                payload: dict[str, Any] = {
                    "event": status,
                    "run_id": rid,
                    "waiting_stage_id": run.get("waiting_stage_id"),
                    "pending_stages": run.get("pending_stages"),
                    "transitions": events,
                    "stages": {
                        sid: {
                            "status": st.get("status"),
                            "detail": st.get("detail"),
                            "error": st.get("error"),
                            "artifacts": [
                                {"filename": a["filename"], "abs_path": str((run_dir / a["rel_path"]).resolve())}
                                for a in st.get("artifacts", [])
                            ],
                        }
                        for sid, st in run.get("stages", {}).items()
                        if st.get("status") != "pending"
                    },
                }
                if status == "error":
                    payload["comfy_logs"] = _collect_comfy_log_tails(ROOT, 80)
                return payload
            await asyncio.sleep(poll_s)
        return {"event": "timeout", "run_id": rid, "transitions": events, "last_snapshot": last_snapshot}

    if name == "pipeline_tail_logs":
        rid = str(args.get("run_id") or "")
        run_lines = int(args.get("run_lines") or 40)
        comfy_lines = int(args.get("comfy_lines") or 60)
        res: dict[str, Any] = {"comfy_logs": _collect_comfy_log_tails(ROOT, comfy_lines)}
        if rid:
            run = mgr.active_states.get(rid) or mgr.load_run(rid)
            if not run:
                raise FileNotFoundError(f"Run not found: {rid}")
            res["run_status"] = run.get("status")
            res["stage_errors"] = {sid: st.get("error") for sid, st in run.get("stages", {}).items() if st.get("error")}
            res["run_logs"] = run.get("logs", [])[-run_lines:]
        return res

    if name == "pipeline_get_workflow":
        wf_name = str(args["workflow_name"])
        if not wf_name.endswith(".json"):
            wf_name += ".json"
        p = (WORKFLOWS_DIR / wf_name).resolve()
        if p.parent != WORKFLOWS_DIR.resolve() or not p.is_file():
            raise FileNotFoundError(f"Workflow not found: {wf_name}")
        return json.loads(p.read_text(encoding="utf-8"))

    if name == "pipeline_patch_workflow":
        wf_name = str(args["workflow_name"])
        node_id = str(args["node_id"])
        inputs_patch = args.get("inputs_patch") or {}
        if not wf_name.endswith(".json"):
            wf_name += ".json"
        p = (WORKFLOWS_DIR / wf_name).resolve()
        if p.parent != WORKFLOWS_DIR.resolve() or not p.is_file():
            raise FileNotFoundError(f"Workflow not found: {wf_name}")
        wf = json.loads(p.read_text(encoding="utf-8"))
        if node_id not in wf:
            raise KeyError(f"Node '{node_id}' not found in {wf_name}")
        ct = wf[node_id]["class_type"]
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4.0)) as sess:
                async with sess.get(f"{mgr._worker(0)['url']}/object_info/{ct}") as r:
                    if r.status == 200:
                        oi = await r.json()
                        schema = oi.get(ct, {})
                        valid_keys = set(schema.get("input", {}).get("required", {}).keys()) | set(schema.get("input", {}).get("optional", {}).keys())
                        if valid_keys:
                            bad = [k for k in inputs_patch if k not in valid_keys]
                            if bad:
                                raise ValueError(f"Invalid input keys for {ct}: {bad}. Valid: {sorted(valid_keys)}")
        except aiohttp.ClientError:
            pass
        wf[node_id]["inputs"].update(inputs_patch)
        p.write_text(json.dumps(wf, indent=2) + "\n", encoding="utf-8")
        _emit_ai_activity(mgr, name, f"AI zaktualizowało workflow {wf_name} (node {node_id})")
        return {"status": "patched", "workflow": wf_name, "node_id": node_id, "class_type": ct, "updated_inputs": inputs_patch}

    if name == "pipeline_blender_roundtrip":
        action = str(args["action"])
        rid = str(args["run_id"])
        stage_id = str(args["stage_id"])
        if action == "send":
            res = await asyncio.to_thread(mgr.send_artifact_to_blender, rid, stage_id, args.get("rel_path"))
            _emit_ai_activity(mgr, name, f"AI wysłało {stage_id} do Blendera", run_id=rid, stage_id=stage_id)
            return res
        if action == "pull":
            res = await asyncio.to_thread(mgr.pull_from_blender_to_stage, rid, stage_id)
            _emit_ai_activity(mgr, name, f"AI pobrało zmodyfikowany model z Blendera do {stage_id}", run_id=rid, stage_id=stage_id, focus=True)
            return res
        raise ValueError("action must be 'send' or 'pull'")

    if name == "pipeline_ui_focus":
        rid = args.get("run_id")
        sid = args.get("stage_id")
        note = str(args.get("note") or "").strip()
        actor = str(args.get("actor") or "AI (MCP)")
        evt = {"run_id": rid, "stage_id": sid, "note": note, "actor": actor, "ts": time.time()}
        mgr.last_ai_event = evt
        mgr.broadcast("ui_focus", evt)
        return {"status": "ok", **evt}

    raise ValueError(f"Unknown tool: {name}")


def mount_mcp_http(app: web.Application, mgr: Any) -> None:
    sessions: dict[str, dict[str, Any]] = {}

    def _cors_headers(session_id: str | None = None) -> dict[str, str]:
        h = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version",
            "Access-Control-Expose-Headers": "Mcp-Session-Id",
        }
        if session_id:
            h["Mcp-Session-Id"] = session_id
        return h

    async def _handle_rpc(msg: dict[str, Any], session_id: str) -> dict[str, Any] | None:
        method = msg.get("method")
        req_id = msg.get("id")
        params = msg.get("params") or {}

        # Notifications have no id -> no JSON-RPC response object
        if req_id is None:
            return None

        try:
            if method == "initialize":
                client_proto = str(params.get("protocolVersion") or PROTOCOL_VERSION)
                chosen_proto = client_proto if client_proto in ("2024-11-05", "2025-03-26", "2025-06-18") else PROTOCOL_VERSION
                sessions[session_id] = {"created_at": time.time(), "client": params.get("clientInfo")}
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": chosen_proto,
                        "capabilities": {
                            "tools": {"listChanged": False},
                        },
                        "serverInfo": SERVER_INFO,
                        "instructions": (
                            "3D Character Pipeline Studio Dual-GPU (2x RTX 3090). You share the exact same live workspace "
                            "with the human user in the Studio UI. Use pipeline_status, pipeline_list_runs, pipeline_create_run, "
                            "pipeline_update_run, pipeline_approve_next, pipeline_rerun_stage, pipeline_watch_until_event, "
                            "pipeline_blender_roundtrip, and pipeline_ui_focus to collaborate seamlessly."
                        ),
                    },
                }

            if method == "ping":
                return {"jsonrpc": "2.0", "id": req_id, "result": {}}

            if method == "tools/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SCHEMA}}

            if method == "tools/call":
                tool_name = str(params.get("name") or "")
                tool_args = params.get("arguments") or {}
                try:
                    data = await _call_tool(mgr, tool_name, tool_args)
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}],
                            "isError": False,
                        },
                    }
                except Exception as exc:
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": f"Error executing {tool_name}: {exc}"}],
                            "isError": True,
                        },
                    }

            if method == "resources/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}

            if method == "prompts/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": []}}

            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": str(exc)},
            }

    async def mcp_options(_req: web.Request) -> web.Response:
        return web.Response(status=204, headers=_cors_headers())

    async def mcp_get(req: web.Request) -> web.Response:
        accept = req.headers.get("Accept", "")
        if "text/event-stream" in accept and "application/json" not in accept:
            return web.Response(status=405, text="Streamable HTTP server does not offer unsolicited SSE on GET; use POST /mcp.", headers=_cors_headers())
        return web.json_response(
            {
                "name": SERVER_INFO["name"],
                "version": SERVER_INFO["version"],
                "transport": "streamable-http",
                "endpoint": f"http://{mgr.host}:{mgr.port}/mcp",
                "protocol": PROTOCOL_VERSION,
                "tools": [t["name"] for t in TOOLS_SCHEMA],
                "ui_url": f"http://{mgr.host}:{mgr.port}/",
            },
            headers=_cors_headers(),
        )

    async def mcp_delete(req: web.Request) -> web.Response:
        sid = req.headers.get("Mcp-Session-Id")
        if sid:
            sessions.pop(sid, None)
        return web.Response(status=204, headers=_cors_headers())

    async def mcp_post(req: web.Request) -> web.Response:
        session_id = req.headers.get("Mcp-Session-Id") or str(uuid.uuid4())
        try:
            body = await req.json()
        except Exception:
            return web.json_response(
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Invalid JSON"}},
                status=400,
                headers=_cors_headers(session_id),
            )

        if isinstance(body, list):
            responses = []
            for item in body:
                if isinstance(item, dict):
                    res = await _handle_rpc(item, session_id)
                    if res is not None:
                        responses.append(res)
            if not responses:
                return web.Response(status=202, headers=_cors_headers(session_id))
            return web.json_response(responses, headers=_cors_headers(session_id))

        if isinstance(body, dict):
            res = await _handle_rpc(body, session_id)
            if res is None:
                return web.Response(status=202, headers=_cors_headers(session_id))
            return web.json_response(res, headers=_cors_headers(session_id))

        return web.json_response(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid JSON-RPC request"}},
            status=400,
            headers=_cors_headers(session_id),
        )

    app.router.add_route("OPTIONS", "/mcp", mcp_options)
    app.router.add_get("/mcp", mcp_get)
    app.router.add_post("/mcp", mcp_post)
    app.router.add_delete("/mcp", mcp_delete)
