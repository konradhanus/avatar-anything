# Contributing to Avatar-Anything

**Avatar-Anything** is an open-source, community-driven local 3D character pipeline (Apache-2.0). Contributions of all sizes — from GPU benchmarks and translations to new ComfyUI workflow adapters and game-engine export bridges — are warmly welcome!

---

## High-Impact Areas Where You Can Help

1. **GPU & Hardware Profiles (`installer/hardware_profiles.json`)**
   - Test on 8 GB / 12 GB / 16 GB NVIDIA GPUs, AMD ROCm (Linux), or Apple Silicon MPS, and submit real VRAM timings and optimal flags.
2. **New Open-Source Model Adapters (`workflows_api/`)**
   - Add Apache-2.0 / MIT model presets for concept art, multi-view, retopology, PBR baking, or non-region-restricted text-to-motion!
3. **Game Engine Export Bridges (`scripts/`)**
   - Improve Unity 6 Humanoid Avatar / URP material presets, Unreal Engine 5.5 Skeleton retargeting, or Godot 4.4 glTF import scripts.
4. **UI & Translations (`runner/ui/src/i18n/translations.tsx` & `docs/i18n/`)**
   - Add new languages (Japanese, Korean, Spanish, Italian, Turkish, Arabic, etc.) or refine existing translations.
5. **MCP Agent Workflows (`mcp/` & `runner/mcp_http.py`)**
   - Add automated quality-gate tools, batch prompt generators, or Blender scene validators.

---

## Copyright & Licensing Rules for Pull Requests

- **Flow-Only Policy:** Never commit third-party model weights (`.safetensors`, `.gguf`, `.ckpt`), third-party ComfyUI custom node repositories, or proprietary game assets.
- **License Clarity:** All code submitted to `avatar-anything` is contributed under the **Apache License 2.0**. If integrating a new external tool or model, document its exact upstream URL, SPDX license, and any commercial/regional restrictions in `THIRD_PARTY_LICENSES.md` and `installer/hardware_profiles.json`.
- **Clean Paths:** Never commit hardcoded local drive paths (`C:\...`, `F:\...`, `/Users/...`) — resolve everything from `AVATAR_ANYTHING_ROOT` or `pipeline_config.json`.

---

## Local Development Workflow

```bash
git clone https://github.com/konradhanus/avatar-anything.git
cd avatar-anything

# Backend + MCP server
python -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -r requirements.txt

# Studio Web UI (React 19 + Three.js + Tailwind v4 + Liquid Glass)
cd runner/ui
npm install
npm run dev                 # http://localhost:5173 (proxies /api, /runs, /mcp -> :8765)
```

Before opening a pull request:
- Run `npm run build` inside `runner/ui` to confirm zero TypeScript errors.
- Run `python -m py_compile runner/server.py runner/mcp_http.py mcp/pipeline_mcp_server.py installer/setup_avatar_anything.py`.
- Open a clear PR describing what GPU / OS you tested on!
