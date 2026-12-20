"""Active run watchdog — blocks until a pipeline run hits error, waiting_approval, or done.

When launched as a background command by Antigravity, the agent wakes up automatically
the instant this script exits on an error (with full ComfyUI traceback printed) or completion.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

STUDIO_URL = "http://127.0.0.1:8765"


def fetch(path: str) -> dict:
    with urllib.request.urlopen(f"{STUDIO_URL}{path}", timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def latest_comfy_log() -> Path | None:
    cands = []
    p = Path(__file__).resolve().parent.parent / "logs" / "comfyui_api_gpu0.log"
    if p.is_file():
        cands.append(p)
    brain = Path.home() / ".gemini" / "antigravity-cli" / "brain"
    if brain.is_dir():
        for f in brain.glob("*/.system_generated/tasks/task-*.log"):
            try:
                if "[ComfyUI API]" in f.read_text(encoding="utf-8", errors="ignore")[:400]:
                    cands.append(f)
            except OSError:
                pass
    return max(cands, key=lambda x: x.stat().st_mtime) if cands else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id")
    ap.add_argument("--interval", type=float, default=3.0)
    args = ap.parse_args()

    seen: dict[str, str] = {}
    print(f"[WATCH] Monitoring run {args.run_id}...", flush=True)
    while True:
        try:
            cur = fetch(f"/api/runs/{args.run_id}")
        except Exception as e:
            print(f"[WATCH] Studio fetch error: {e}", flush=True)
            time.sleep(args.interval)
            continue

        for sid, st in cur.get("stages", {}).items():
            sig = f"{st.get('status')} | {st.get('detail')}"
            if seen.get(sid) != sig and st.get("status") != "pending":
                seen[sid] = sig
                print(f"[STAGE] {sid:15s} -> {sig} (arts={len(st.get('artifacts', []))})", flush=True)

        status = cur.get("status")
        if status in ("error", "done", "waiting_approval", "cancelled"):
            print(f"\n[WATCH RESULT] status={status}", flush=True)
            for sid, st in cur.get("stages", {}).items():
                if st.get("error"):
                    print(f"[ERROR STAGE] {sid}: {st['error']}", flush=True)
            if status == "error":
                clog = latest_comfy_log()
                if clog:
                    lines = clog.read_text(encoding="utf-8", errors="replace").splitlines()
                    print(f"\n=== COMFY LOG TAIL ({clog}) ===", flush=True)
                    print("\n".join(lines[-50:]), flush=True)
                return 2
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
