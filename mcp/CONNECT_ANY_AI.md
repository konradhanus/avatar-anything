# Connecting Any AI Agent to Avatar Anything (MCP)

**Avatar Anything Studio** exposes **two identical Model Context Protocol (MCP) transports** backed by the exact same live server as the web UI — so you can generate 3D characters manually in the browser, delegate them to an AI coding agent, or collaborate live in real time.

---

## Option 1: Streamable HTTP (Recommended — Zero Extra Processes)

When **Avatar Anything Studio** is running locally, the MCP endpoint is automatically active at:

```text
http://127.0.0.1:8765/mcp
```

Add to Claude Code, Cursor, Windsurf, Antigravity, Codex, or VS Code:

```json
{
  "mcpServers": {
    "avatar-anything": {
      "url": "http://127.0.0.1:8765/mcp"
    }
  }
}
```

---

## Option 2: Stdio Transport (Auto-Starts Studio if Offline)

```json
{
  "mcpServers": {
    "avatar-anything": {
      "command": "python",
      "args": ["/path/to/avatar-anything/mcp/pipeline_mcp_server.py"]
    }
  }
}
```

---

## Available MCP Tools (16 Tools)

- `pipeline_status` — Live GPU/Dual-GPU telemetry, VRAM usage, active runs, 10-stage readiness, Blender MCP status
- `pipeline_start_workers` — Start ComfyUI GPU0 / GPU1 / all workers and optional Blender MCP
- `pipeline_list_runs` / `pipeline_get_run` — List projects and inspect full stage artifact paths (`abs_path`)
- `pipeline_create_run` — Create and launch a new 3D character run (supports concurrent Dual-GPU execution)
- `pipeline_update_run` — Live collaborative edits to prompt, pose (`t_pose`/`a_pose_wide`), quality (`1024`/`1536`), retopo, and motion list
- `pipeline_approve_next` — Approve a paused stage or switch to full-auto execution
- `pipeline_rerun_stage` — Retry any single stage or cascade downstream with new seed/params
- `pipeline_set_mode` / `pipeline_cancel_run` — Switch step-by-step vs full-auto or cancel active runs
- `pipeline_watch_until_event` / `pipeline_tail_logs` — Stream live stage events and diagnose ComfyUI worker logs
- `pipeline_get_workflow` / `pipeline_patch_workflow` — Inspect and hot-patch ComfyUI API workflow JSONs with `/object_info` validation
- `pipeline_blender_roundtrip` — Push any stage's 3D mesh to Blender and pull sculpt/edit revisions back into the flow
- `pipeline_ui_focus` — Focus a project/stage in the user's open Studio UI with a collaboration banner note
