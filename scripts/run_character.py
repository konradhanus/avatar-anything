"""CLI automation trigger for 3D Character Pipeline Studio (http://127.0.0.1:8765).

Starts a character run either in full automation (--auto) or step-by-step approval (--step),
and streams live stage status & generated artifacts while you watch in the browser.

Example:
    python scripts/run_character.py \
      --name "hussar_01" ^
      --prompt "17th century Polish winged hussar officer in steel breastplate and crimson sash" ^
      --anim "A warrior walks forward calmly and stops." ^
      --auto
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request


def api(base: str, path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        f"{base.rstrip('/')}{path}",
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method="POST" if data is not None else "GET",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def main() -> int:
    p = argparse.ArgumentParser(description="Run 3D character pipeline via Pipeline Studio API")
    p.add_argument("--prompt", required=True, help="Character description prompt")
    p.add_argument("--name", default="", help="Character slug/name")
    p.add_argument("--anim", default="A game character walks forward calmly and stops.", help="HY-Motion animation prompt")
    p.add_argument("--verts", type=int, default=4500, help="LATO.2 target vertex count (200-5000)")
    p.add_argument("--seed", type=int, default=42, help="Random seed")
    p.add_argument("--auto", action="store_true", help="Full automation (run all selected stages without pausing)")
    p.add_argument("--stages", nargs="*", default=None, help="Optional subset of stage IDs (e.g. 01_concept 02_turnaround)")
    p.add_argument("--url", default="http://127.0.0.1:8765", help="Pipeline Studio URL")
    p.add_argument("--no-wait", action="store_true", help="Return immediately after queueing")
    args = p.parse_args()

    st = api(args.url, "/api/status")
    if not st["comfyui"]["online"]:
        print("[CLI] ComfyUI offline — starting ComfyUI API...")
        api(args.url, "/api/comfy/start", {})
        for _ in range(60):
            time.sleep(2)
            if api(args.url, "/api/status")["comfyui"]["online"]:
                break

    run = api(args.url, "/api/runs", {
        "name": args.name,
        "prompt": args.prompt,
        "anim_prompt": args.anim,
        "vert_num": args.verts,
        "seed": args.seed,
        "step_by_step": not args.auto,
        "stages": args.stages,
    })
    run_id = run["id"]
    print(f"[CLI] Started run {run_id} ({'AUTO' if args.auto else 'STEP-BY-STEP'})")
    print(f"[CLI] Watch live in browser: {args.url}")

    if args.no_wait:
        return 0

    seen_logs = 0
    while True:
        time.sleep(2)
        cur = api(args.url, f"/api/runs/{run_id}")
        logs = cur.get("logs", [])
        for line in logs[seen_logs:]:
            print(line, flush=True)
        seen_logs = len(logs)
        status = cur.get("status")
        if status in ("done", "error", "cancelled", "waiting_approval"):
            print(f"[CLI] Run status: {status}")
            if status == "waiting_approval":
                print(f"[CLI] Open {args.url} to inspect & approve next stage.")
            return 0 if status in ("done", "waiting_approval") else 1


if __name__ == "__main__":
    raise SystemExit(main())
