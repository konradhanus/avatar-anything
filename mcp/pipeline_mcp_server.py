"""Stdio MCP Server for ANY AI client (Claude Desktop, Cursor, Antigravity, Codex, Windsurf, etc.).

Connects to the live Dual-GPU 3D Character Pipeline Studio backend (http://127.0.0.1:8765)
— and automatically boots the Studio backend if it is not running yet!
Every action taken via MCP syncs immediately with the human user's open Studio UI.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

STUDIO_URL = os.environ.get("PIPELINE_STUDIO_URL", "http://127.0.0.1:8765").rstrip("/")
COMFY_URL = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8189").rstrip("/")
PIPELINE_ROOT = Path(os.environ.get("AVATAR_ANYTHING_ROOT", os.environ.get("PIPELINE_ROOT", str(Path(__file__).resolve().parent.parent))))
WORKFLOWS_DIR = PIPELINE_ROOT / "workflows_api"
SERVER_SCRIPT = PIPELINE_ROOT / "runner" / "server.py"
COMFY_PYTHON = Path(os.environ.get("AVATAR_ANYTHING_PYTHON", sys.executable if "sys" in globals() else "python"))

mcp = FastMCP("avatar-anything")


def _studio_alive() -> bool:
    try:
        with urllib.request.urlopen(f"{STUDIO_URL}/api/status", timeout=2.0) as resp:
            return resp.status == 200
    except Exception:
        return False


def _ensure_studio_running() -> None:
    if _studio_alive():
        return
    if not SERVER_SCRIPT.is_file():
        return
    py = str(COMFY_PYTHON) if COMFY_PYTHON.is_file() else "python"
    log_path = PIPELINE_ROOT / "runner_server.log"
    fh = open(log_path, "a", encoding="utf-8")
    try:
        subprocess.Popen(
            [py, str(SERVER_SCRIPT), "--host", "127.0.0.1", "--port", "8765"],
            cwd=str(PIPELINE_ROOT),
            stdout=fh,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    finally:
        fh.close()
    for _ in range(20):
        time.sleep(0.5)
        if _studio_alive():
            return


def _http_json(url: str, body: dict[str, Any] | None = None, timeout: float = 30.0) -> dict[str, Any]:
    if url.startswith(STUDIO_URL):
        _ensure_studio_running()
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {url}: {err_body}") from exc


def _mcp_call(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Forward directly to the live Studio /mcp Streamable HTTP endpoint so both transports share 100% identical logic."""
    _ensure_studio_running()
    rpc = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    resp = _http_json(f"{STUDIO_URL}/mcp", rpc, timeout=1860.0)
    if "error" in resp:
        raise RuntimeError(resp["error"].get("message") or str(resp["error"]))
    result = resp.get("result") or {}
    content = result.get("content") or []
    txt = content[0].get("text", "{}") if content else "{}"
    if result.get("isError"):
        raise RuntimeError(txt)
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        return {"text": txt}


@mcp.tool()
def pipeline_status() -> dict[str, Any]:
    """Return live Dual-GPU status of Pipeline Studio, ComfyUI GPU0 (:8189), GPU1 (:8190), GPUs VRAM/temp, Blender MCP, active runs, and 10-stage readiness."""
    return _mcp_call("pipeline_status", {})


@mcp.tool()
def pipeline_start_workers(gpu: str = "all", start_blender: bool = False) -> dict[str, Any]:
    """Start ComfyUI GPU0, GPU1, both ('all'), and/or Blender MCP."""
    return _mcp_call("pipeline_start_workers", {"gpu": gpu, "start_blender": start_blender})


@mcp.tool()
def pipeline_list_runs() -> dict[str, Any]:
    """List all 3D character projects with pose_mode, d3d_quality, status, stage progress, and active_run_ids."""
    return _mcp_call("pipeline_list_runs", {})


@mcp.tool()
def pipeline_get_run(run_id: str, include_logs: bool = True) -> dict[str, Any]:
    """Get full details, errors, logs, and absolute artifact paths (abs_path) for a specific run_id."""
    return _mcp_call("pipeline_get_run", {"run_id": run_id, "include_logs": include_logs})


@mcp.tool()
def pipeline_create_run(
    prompt: str,
    name: str = "",
    pose_mode: str = "t_pose",
    d3d_quality: str = "1024",
    retopo_mode: str = "face_adaptive",
    vert_num: int = 10000,
    seed: int = 42,
    step_by_step: bool = True,
    stages: list[str] | None = None,
    anim_motions: list[dict[str, Any]] | None = None,
    focus_ui: bool = True,
) -> dict[str, Any]:
    """Create and immediately start a new 3D character project (supports 2 concurrent runs on Dual-GPU and live UI sync)."""
    args: dict[str, Any] = {
        "prompt": prompt,
        "pose_mode": pose_mode,
        "d3d_quality": d3d_quality,
        "retopo_mode": retopo_mode,
        "vert_num": vert_num,
        "seed": seed,
        "step_by_step": step_by_step,
        "focus_ui": focus_ui,
    }
    if name:
        args["name"] = name
    if stages is not None:
        args["stages"] = stages
    if anim_motions is not None:
        args["anim_motions"] = anim_motions
    return _mcp_call("pipeline_create_run", args)


@mcp.tool()
def pipeline_update_run(
    run_id: str,
    name: str | None = None,
    prompt: str | None = None,
    pose_mode: str | None = None,
    d3d_quality: str | None = None,
    retopo_mode: str | None = None,
    vert_num: int | None = None,
    seed: int | None = None,
    step_by_step: bool | None = None,
    anim_motions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Collaboratively edit prompt, pose, Direct3D quality, retopo, seed, or motions on an existing project (syncs live to UI)."""
    args: dict[str, Any] = {"run_id": run_id}
    for k, v in (
        ("name", name),
        ("prompt", prompt),
        ("pose_mode", pose_mode),
        ("d3d_quality", d3d_quality),
        ("retopo_mode", retopo_mode),
        ("vert_num", vert_num),
        ("seed", seed),
        ("step_by_step", step_by_step),
        ("anim_motions", anim_motions),
    ):
        if v is not None:
            args[k] = v
    return _mcp_call("pipeline_update_run", args)


@mcp.tool()
def pipeline_approve_next(run_id: str, auto: bool = False, d3d_quality: str | None = None) -> dict[str, Any]:
    """Approve the currently paused stage and continue (auto=True finishes remaining stages without pausing, running HY-Motion in background on GPU1)."""
    args: dict[str, Any] = {"run_id": run_id, "auto": auto}
    if d3d_quality is not None:
        args["d3d_quality"] = d3d_quality
    return _mcp_call("pipeline_approve_next", args)


@mcp.tool()
def pipeline_rerun_stage(
    run_id: str,
    stage_id: str,
    cascade: bool = False,
    step_by_step: bool = True,
    seed: int | None = None,
    prompt: str | None = None,
    pose_mode: str | None = None,
    d3d_quality: str | None = None,
    retopo_mode: str | None = None,
    vert_num: int | None = None,
    anim_prompt: str | None = None,
    anim_motions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run or retry a specific stage (single or cascade) with optional overrides."""
    args: dict[str, Any] = {
        "run_id": run_id,
        "stage_id": stage_id,
        "cascade": cascade,
        "step_by_step": step_by_step,
    }
    for k, v in (
        ("seed", seed),
        ("prompt", prompt),
        ("pose_mode", pose_mode),
        ("d3d_quality", d3d_quality),
        ("retopo_mode", retopo_mode),
        ("vert_num", vert_num),
        ("anim_prompt", anim_prompt),
        ("anim_motions", anim_motions),
    ):
        if v is not None:
            args[k] = v
    return _mcp_call("pipeline_rerun_stage", args)


@mcp.tool()
def pipeline_set_mode(run_id: str, step_by_step: bool) -> dict[str, Any]:
    """Switch a running or paused run between step-by-step approval (True) and full automation (False)."""
    return _mcp_call("pipeline_set_mode", {"run_id": run_id, "step_by_step": step_by_step})


@mcp.tool()
def pipeline_cancel_run(run_id: str | None = None) -> dict[str, Any]:
    """Cancel a specific running project by run_id, or all active runs if omitted."""
    args: dict[str, Any] = {}
    if run_id:
        args["run_id"] = run_id
    return _mcp_call("pipeline_cancel_run", args)


@mcp.tool()
def pipeline_watch_until_event(run_id: str, timeout_seconds: int = 300, poll_interval: float = 2.5) -> dict[str, Any]:
    """Watch an active run until approval pause, completion, error, or timeout (auto-attaches GPU0+GPU1 ComfyUI tracebacks on error)."""
    return _mcp_call(
        "pipeline_watch_until_event",
        {"run_id": run_id, "timeout_seconds": timeout_seconds, "poll_interval": poll_interval},
    )


@mcp.tool()
def pipeline_tail_logs(run_id: str = "", run_lines: int = 40, comfy_lines: int = 60) -> dict[str, Any]:
    """Read latest stage logs for a run AND live ComfyUI GPU0 + GPU1 console logs."""
    return _mcp_call("pipeline_tail_logs", {"run_id": run_id, "run_lines": run_lines, "comfy_lines": comfy_lines})


@mcp.tool()
def pipeline_get_workflow(workflow_name: str) -> dict[str, Any]:
    """Read a ComfyUI API workflow JSON from workflows_api/."""
    return _mcp_call("pipeline_get_workflow", {"workflow_name": workflow_name})


@mcp.tool()
def pipeline_patch_workflow(workflow_name: str, node_id: str, inputs_patch: dict[str, Any]) -> dict[str, Any]:
    """Hot-patch node inputs in workflows_api/<workflow_name> with live ComfyUI /object_info validation."""
    return _mcp_call("pipeline_patch_workflow", {"workflow_name": workflow_name, "node_id": node_id, "inputs_patch": inputs_patch})


@mcp.tool()
def pipeline_blender_roundtrip(action: str, run_id: str, stage_id: str, rel_path: str | None = None) -> dict[str, Any]:
    """Send a stage's 3D mesh to Blender ('send') or pull edited Blender mesh back into the stage ('pull')."""
    args: dict[str, Any] = {"action": action, "run_id": run_id, "stage_id": stage_id}
    if rel_path:
        args["rel_path"] = rel_path
    return _mcp_call("pipeline_blender_roundtrip", args)


@mcp.tool()
def pipeline_ui_focus(run_id: str | None = None, stage_id: str | None = None, note: str = "", actor: str = "AI (MCP)") -> dict[str, Any]:
    """Focus a project/stage in the user's open Studio UI window and optionally show a collaboration banner note."""
    args: dict[str, Any] = {"note": note, "actor": actor}
    if run_id:
        args["run_id"] = run_id
    if stage_id:
        args["stage_id"] = stage_id
    return _mcp_call("pipeline_ui_focus", args)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
