<div align="center">

<a href="https://konradhanus.github.io/avatar-anything/">
  <img src="assets/brand/banner.png" alt="Avatar Anything — Text to Game-Ready Animated 3D Characters, 100% Local" width="960" />
</a>

<br />

<p>
  <strong>Turn a single text prompt into a rigged, 2K PBR textured, animated game-ready 3D character — 100% locally on your own GPU.</strong><br />
  <em>10-Stage Orchestration Flow · Dual-GPU Parallelism · Interactive Web Studio · Blender 4.2 Roundtrip · Native MCP Server (16 Tools)</em>
</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-38BDF8?style=flat-square" alt="Apache-2.0 License" /></a>
  <a href="https://konradhanus.github.io/avatar-anything/"><img src="https://img.shields.io/badge/website-GitHub%20Pages-0EA5E9?style=flat-square&logo=githubpages&logoColor=white" alt="Website" /></a>
  <a href="mcp/CONNECT_ANY_AI.md"><img src="https://img.shields.io/badge/MCP-16%20Tools%20(HTTP%20%2B%20stdio)-10B981?style=flat-square" alt="MCP Server" /></a>
  <a href="#gpu-hardware-profiles"><img src="https://img.shields.io/badge/GPU-8GB%20to%2048GB%2B%20VRAM-E85D3F?style=flat-square" alt="GPU Support" /></a>
  <a href="THIRD_PARTY_LICENSES.md"><img src="https://img.shields.io/badge/flow--only-Models%20Downloaded%20Separately-64748B?style=flat-square" alt="Flow-Only Architecture" /></a>
  <a href="https://konradhanus.github.io/avatar-anything/#support"><img src="https://img.shields.io/badge/Sponsor-Buy%20Me%20a%20Coffee-F59E0B?style=flat-square&logo=stripe&logoColor=white" alt="Support & Sponsor" /></a>
</p>

<p>
  <sub>
    <strong>English</strong> ·
    <a href="docs/i18n/README.zh-CN.md">简体中文</a> ·
    <a href="docs/i18n/README.pl.md">Polski</a> ·
    <a href="docs/i18n/README.de.md">Deutsch</a> ·
    <a href="docs/i18n/README.fr.md">Français</a> ·
    <a href="docs/i18n/README.pt-BR.md">Português</a> ·
    <a href="docs/i18n/README.hi.md">हिन्दी</a>
  </sub>
</p>

<p>
  <a href="https://konradhanus.github.io/avatar-anything/"><img src="https://img.shields.io/badge/Live%20Showcase%20%26%20GPU%20Selector-0284C7?style=for-the-badge" height="38" alt="Live Showcase" /></a>
  &nbsp;
  <a href="#one-command-install"><img src="https://img.shields.io/badge/Quick%20Install-1E293B?style=for-the-badge" height="38" alt="Quick Install" /></a>
  &nbsp;
  <a href="https://konradhanus.github.io/avatar-anything/#support"><img src="https://img.shields.io/badge/Sponsor%20%2F%20Buy%20Me%20a%20Coffee-E85D3F?style=for-the-badge" height="38" alt="Sponsor" /></a>
</p>

</div>

---

## Real Output: Prompt to Animated Game-Ready 3D Character

Every image and animation below was captured directly from a real local run of **Avatar Anything Studio** (zero cloud rendering, zero hand-touched mockups).

<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/showcase/pipeline-stages.gif" alt="10-Stage Pipeline Evolution from Concept Art to Animated Game Export" width="100%" /><br />
      <sub><strong>10-Stage Evolution</strong> — Concept Art → Turnaround → Coarse 3D → 1536 Sculpt → Watertight → Face Retopo → 2K PBR → Rig → Motion → GLB/FBX</sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/showcase/knight-animation.gif" alt="Live 3D Skeletal Animation Turntable of Generated Knight" width="100%" /><br />
      <sub><strong>Live Stage 09 Export</strong> — 19,980 tris · 65 skinned bones · 2K PBR + Baked Normal Map · 12 skeletal animation clips</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="assets/showcase/pipeline-stages-grid.png" alt="All 10 Pipeline Stages Side by Side" width="960" /><br />
  <sub>All 10 real stages of <code>Rycerz_Knight</code> with verified execution timings on 2× RTX 3090 (48 GB total VRAM).</sub>
</p>

<details>
<summary><strong>View Live Studio UI Screenshots & Multi-Character Gallery</strong></summary>
<br />

<p align="center">
  <img src="assets/showcase/studio-workspace.png" alt="Avatar Anything Studio UI — Stage 06 2K PBR Texturing" width="960" /><br />
  <sub>Interactive WebGL Studio UI showing 10-stage live readiness, project batch queue, Blender roundtrip controls, and 3D viewport.</sub>
</p>

<p align="center">
  <img src="assets/showcase/studio-export-animated.png" alt="Avatar Anything Studio UI — Stage 09 Animated Export" width="960" /><br />
  <sub>Stage 09 Game Export playing skeletal <code>attack (2.5s)</code> clip live in Three.js with one-click <code>.blend</code>, <code>.fbx</code>, and <code>.glb</code> downloads.</sub>
</p>

<p align="center">
  <img src="assets/showcase/characters-gallery.png" alt="4 Generated 2K PBR 3D Characters Gallery" width="960" /><br />
  <sub>Four distinct 3D characters generated end-to-end in a single unattended local batch queue.</sub>
</p>

</details>

---

## Why Avatar Anything?

Generating a single 3D static mesh is easy. Turning a text prompt into an **actually usable, watertight, cleanly retopologized, 2K PBR-textured, properly skinned, multi-animation game-ready `.glb` / `.fbx` character** usually requires gluing together 10+ disconnected repositories, custom Python environments, Blender scripts, and manual UV/normal-map/weight fixes.

**Avatar Anything** connects best-in-class open models and tools into **one unified local orchestration flow**:

- **Flow-Only & Copyright-Clean:** This repository contains **only** the orchestration server, UI, MCP bridge, hardware installer, Blender retargeting/retopology scripts, and API workflow JSON graphs (Apache-2.0). All external tools (`ComfyUI`, custom nodes, `Blender`) and model weights are downloaded **separately** by the user under their own upstream licenses.
- **Hardware-Aware Installer (8 GB to 48 GB+ VRAM):** Automatically detects your GPU(s) on first run — or lets you choose your exact hardware tier — and configures quantization, offload flags, and parallel Dual-GPU workers automatically.
- **License-Track Selector:** Choose between a **Commercial-Safe Track** (`Apache-2.0` / `MIT` models only, EU/UK/KR compliant) or the **Full Research Track** before downloading a single checkpoint.
- **Human + AI Agent Collaboration (16 MCP Tools):** Work directly in the live browser Studio UI (`http://127.0.0.1:8765`), or connect Claude Code, Cursor, Antigravity, Windsurf, or Codex via Streamable HTTP (`http://127.0.0.1:8765/mcp`) or `stdio`.
- **Blender 4.2 Roundtrip:** Send any stage's mesh to Blender with one click, edit or sculpt, pull it back into the pipeline, and export Unity/Unreal/Godot-ready `.glb` + `.fbx` + `.blend` with baked 2K Normal Maps and Swing+Twist retargeted animations.

---

## One-Command Install

The installer creates an isolated `.venv`, builds the Studio UI, detects your GPU(s), and launches the **Interactive GPU & License Wizard** so you choose your exact hardware profile and model compliance track before anything heavy downloads.

### Windows (PowerShell)
```powershell
irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex
```

### Linux / macOS (Bash)
```bash
curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash
```

### Manual / Reconfigure GPU Anytime
```bash
git clone https://github.com/konradhanus/avatar-anything.git
cd avatar-anything
python installer/setup_avatar_anything.py
```

Non-interactive example (16 GB GPU + Commercial-Safe Apache/MIT models):
```bash
python installer/setup_avatar_anything.py --profile single_16gb --track commercial_safe --non-interactive
```

---

## GPU Hardware Profiles

Pick your GPU at install time (or let `setup_avatar_anything.py` auto-detect it). The installer tunes VRAM flags, precision (`INT8` / `FP8` / `Q4_0 GGUF`), worker count, and active stages automatically:

| Profile ID | Hardware Examples | VRAM | Workers | Direct3D / Tex | Active Pipeline Capabilities |
|---|---|---:|---:|---|---|
| `dual_48gb` | 2× RTX 3090 / 4090 / A6000 | 48 GB+ | 2 (Parallel) | `1536 Hero` / 2K PBR | Full 10 stages, parallel Stage 02+03, split-GPU 06b+06c PBR bake, background Stage 08 motion, 2 concurrent jobs |
| `single_24gb` | RTX 3090 / 4090 / 5090 / A5000 | 24–32 GB | 1 | `1536 Hero` / 2K PBR | Full 10 stages sequentially with INT8 / FP8 / Q4_0 GGUF quantization |
| `single_16gb` | RTX 4060 Ti 16G / 4070 Ti S / 4080 / 5080 | 16 GB | 1 (`--lowvram`) | `1024 Fast` / 2K PBR | Full pipeline using FLUX.2 Klein 4B (`Apache-2.0`), Direct3D 1024, auto VRAM flush between stages |
| `single_12gb` | RTX 3060 12G / 4070 / 4070 S / 5070 | 12 GB | 1 (`--lowvram --cpu-vae`) | Coarse+Retopo / 1K PBR | Stages 01, 02, 03, 05, 05b, 06 (1K), 07, 09 with GGUF Q4 + CPU VAE offload |
| `single_8gb` | RTX 3060 Ti / 3070 / 4060 | 8 GB | 1 (`--novram --cpu-vae`) | Core 3D + Rig | Stages 01, 03, 05b Face Retopo, 07 Auto-Rig, 09 Export locally (+ optional remote worker) |
| `apple_or_remote` | Apple M2/M3/M4 (32 GB+) or Laptop + RunPod/Vast.ai | Unified / Remote | 1 Local or Remote | Configurable | Local Studio UI + MCP + Blender 4.2 connected to local MPS or remote `--remote-comfy-url` GPU |

---

## The 10-Stage Flow & Verified Timings

Measured on a real completed run (`Rycerz_Knight`, 1536 Hero, 12 animation clips, 2× RTX 3090):

| Stage | Name | External Engine / Model (Downloaded Separately) | Real Timing | Output Artifact |
|---|---|---|---:|---|
| **01** | Concept Art | Qwen-Image 2512 *(Apache-2.0)* or Qwen-Image 2.1 *(Research)* | `128.6s` | Front T-pose / A-pose PNG |
| **02** | Turnaround Views | Qwen-Image-Edit 2511 + Lightning + Multiple-Angles LoRA | `890.0s` | Left, Back, Right orthogonal PNGs |
| **03** | Coarse 3D Mesh | VecShape INT8 *(MIT)* *(runs in parallel on GPU1!)* | `77.0s` | Coarse `.glb` volume |
| **04** | High-Poly Sculpt | Direct3D-V3 Multiview `1024` or `1536` *(MIT)* | `1213.0s` | High-detail multi-million-tri `.glb` |
| **05** | Watertight Cleanup | WTiVo Watertight Voxel + LODTailor Trimmer | `70.9s` | Manifold watertight `.glb` |
| **05b** | Character Retopo | **Face-Priority CuMesh + Blender 4.2** or LATO.2 *(MIT)* | `36.1s` | Clean ~10k-vert game mesh `.glb` |
| **06** | 2K PBR Texturing | UltraTex + FLUX.2 Klein 4B *(Apache-2.0)* / 9B *(Research)* | `386.6s` | 2K Albedo + Metallic/Roughness `.glb` |
| **07** | Auto-Rig & Skin | SkinTokens INT8 *(MIT)* (65-bone humanoid skeleton) | `94.6s` | Rigged & skinned `.glb` |
| **08** | Text-to-Motion | Optional HY-Motion 1.0 *(Research, non-EU/UK/KR)* or FBX/BVH import | `293.5s` | 12 motion clips (`.fbx`) |
| **09** | Game-Ready Export | **Custom Blender 4.2 Retargeter + 2K Normal Map Baker** | `34.1s` | Final `.glb` + `.fbx` + `.blend` |

---

## Flow-Only Architecture

```mermaid
flowchart LR
    User["Human (Web Studio UI)"] --> Server["Avatar Anything Orchestrator\n(Apache-2.0 · runner/server.py)"]
    Agent["AI Agent (Claude / Cursor / Codex)"] -->|MCP HTTP / stdio\n16 Tools| Server
    Server -->|HTTP + WebSocket API\nSeparate Process| Comfy0["ComfyUI Worker GPU 0\n(GPL-3.0 · Installed Separately)"]
    Server -->|HTTP + WebSocket API\nOptional Dual-GPU| Comfy1["ComfyUI Worker GPU 1\n(GPL-3.0 · Installed Separately)"]
    Server -->|CLI Subprocess / TCP\nSeparate Process| Blender["Blender 4.2 LTS\n(GPL-3.0 · Installed Separately)"]
    Blender --> Export["100% Yours: Game-Ready\n.GLB / .FBX / .BLEND"]
```

---

## Connect Any AI Agent (MCP)

Start Avatar Anything Studio and point Claude Code, Cursor, Antigravity, Windsurf, or Codex to the built-in Streamable HTTP endpoint:

```json
{
  "mcpServers": {
    "avatar-anything": {
      "url": "http://127.0.0.1:8765/mcp"
    }
  }
}
```

See [`mcp/CONNECT_ANY_AI.md`](mcp/CONNECT_ANY_AI.md) for stdio setup and the full list of all **16 MCP tools** (`pipeline_create_run`, `pipeline_approve_next`, `pipeline_blender_roundtrip`, `pipeline_patch_workflow`, `pipeline_ui_focus`, and more).

---

## Licensing, Copyright & Commercial Safety

**We only own the orchestration flow — never third-party models.**

- **Avatar Anything (`runner/`, `mcp/`, `scripts/`, `installer/`, `workflows_api/`, `docs/`)**: Licensed under **[Apache License 2.0](LICENSE)** (`NOTICE` included).
- **Bundled Liquid Glass WebGL2 UI (`runner/ui/src/components/liquid-glass/`)**: Copyright Bilal Gursen, **MIT License**.
- **External Tools & AI Models**: Downloaded separately by the user. See the full component-by-component audit in **[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)**!

> [!IMPORTANT]
> **Commercial Use & Regional Restrictions:**
> - **Commercial-Safe Track (`--track commercial_safe`)**: Uses **Apache-2.0 & MIT** weights only (`Qwen-Image 2512`, `Qwen-Image-Edit 2511`, `VecShape`, `Direct3D-S2/V3`, `FLUX.2 Klein 4B`, `SkinTokens`, `BiRefNet`) + Blender CLI export. Safe for commercial games & EU/UK/KR developers.
> - **Research Track Warnings**: `FLUX.2 [klein] 9B` (FLUX Non-Commercial) and `Qwen-Image 2.1` (Research) are **non-commercial**. Tencent `HY-Motion 1.0` and `Hunyuan3D-2.1` are explicitly **excluded in the EU, UK, and South Korea** under the Tencent Community License — skip them if you are in those regions or shipping commercially, and drop Mixamo / BVH / custom FBX motions directly into Stage 09 instead!

Read the full ecosystem & open-source monetization research in [`docs/MONETIZATION_AND_ECOSYSTEM.md`](docs/MONETIZATION_AND_ECOSYSTEM.md).

---

## Sponsors & Support

If **Avatar Anything** saves you hours of 3D character production, consider supporting local open-source development:

- **Buy Me a Coffee / Stripe Support:** [konradhanus.github.io/avatar-anything/#support](https://konradhanus.github.io/avatar-anything/#support)
- **GitHub Sponsors:** [github.com/sponsors/konradhanus](https://github.com/sponsors/konradhanus)
- **Become a Silver / Gold / Platinum Sponsor:** See [`SPONSORS.md`](SPONSORS.md) and [`sponsors.json`](sponsors.json) — adding your logo takes one pull request or sponsor checkout!

---

<div align="center">
  <sub>Built with craft by <a href="https://github.com/konradhanus">Konrad Hanus</a> · Licensed under <a href="LICENSE">Apache-2.0</a> · All third-party tools and models remain property of their respective authors.</sub>
</div>
