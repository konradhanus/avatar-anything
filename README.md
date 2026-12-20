<div align="center">

<a href="https://konradhanus.github.io/avatar-anything/">
  <img src="assets/brand/banner.png" alt="Avatar-Anything — 3D Character Pipeline Studio" width="960" />
</a>

<h1>Avatar-Anything — 3D Character Pipeline Studio</h1>

<p>
  <strong>Turn a single text prompt into a rigged, 2K PBR textured, animated game-ready 3D character — 100% locally on your own GPU.</strong><br />
  <em>10-Stage Local AI Flow · Single &amp; Dual-GPU · Liquid Glass WebGL2 Studio (7 Languages) · Blender 4.2 Roundtrip · Native MCP Server (16 Tools)</em>
</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-38BDF8?style=flat-square" alt="Apache-2.0 License" /></a>
  <a href="https://konradhanus.github.io/avatar-anything/"><img src="https://img.shields.io/badge/website-GitHub%20Pages-0EA5E9?style=flat-square&logo=githubpages&logoColor=white" alt="Website" /></a>
  <a href="mcp/CONNECT_ANY_AI.md"><img src="https://img.shields.io/badge/MCP-16%20Tools%20(HTTP%20%2B%20stdio)-10B981?style=flat-square" alt="MCP Server" /></a>
  <a href="#minimum-requirements--gpu-profiles"><img src="https://img.shields.io/badge/GPU-8GB%20to%2048GB%2B%20VRAM-E85D3F?style=flat-square" alt="GPU Support" /></a>
  <a href="CONTRIBUTING.md"><img src="https://img.shields.io/badge/PRs-Welcome%20%26%20Community-8B5CF6?style=flat-square" alt="PRs Welcome" /></a>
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
  <a href="#how-to-install--run-locally"><img src="https://img.shields.io/badge/Run%20Locally%20(1%20Command)-1E293B?style=for-the-badge" height="38" alt="Quick Install" /></a>
  &nbsp;
  <a href="https://konradhanus.github.io/avatar-anything/#support"><img src="https://img.shields.io/badge/Sponsor%20%2F%20Buy%20Me%20a%20Coffee-E85D3F?style=for-the-badge" height="38" alt="Sponsor" /></a>
</p>

</div>

---

## What You Can Build — Real Local Captures

Every GIF and screenshot below was recorded directly from a live local session of **Avatar-Anything - 3D Character Pipeline Studio** (zero cloud rendering, zero hand-touched mockups).

<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/showcase/pipeline-stages.gif" alt="10-Stage Pipeline Evolution from Concept Art to Animated Game Export" width="100%" /><br />
      <sub><strong>10-Stage Step-by-Step Evolution</strong> — Concept Art → Turnaround → Coarse 3D → 1536 Sculpt → Watertight → Face Retopo → 2K PBR → Rig → Motion → GLB/FBX</sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/showcase/knight-animation.gif" alt="Live 3D Skeletal Animation Turntable of Generated Knight" width="100%" /><br />
      <sub><strong>Live Stage 09 Game Export</strong> — 19,980 tris · 65 skinned bones · 2K PBR + Baked Normal Map · 12 skeletal animation clips</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="assets/showcase/multi-character-showcase.gif" alt="6 Distinct 2K PBR 3D Characters Generated Locally" width="100%" /><br />
      <sub><strong>6 Distinct 2K PBR Characters</strong> — Armored Knight, Villager, Castellan, Archer, Musketeer &amp; Priest generated in one unattended batch queue</sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/showcase/dual-vs-single-gpu.gif" alt="Dual-GPU Parallel vs Single-GPU Sequential Execution Comparison" width="100%" /><br />
      <sub><strong>Dual-GPU Parallel vs. Single-GPU Flow</strong> — Automatic GPU detection splits Turnaround+Coarse, Albedo+MR PBR &amp; Motion across 2 cards, or runs cleanly on 1 card</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="assets/showcase/pipeline-stages-grid.png" alt="All 10 Pipeline Stages Side by Side" width="960" /><br />
  <sub>All 10 real stages of <code>Rycerz_Knight</code> with verified timings on 2× RTX 3090 (48 GB total VRAM).</sub>
</p>

<details>
<summary><strong>View Live Liquid Glass Studio UI Screenshots (7-Language Auto-Detect UI + 6-Character Sheet)</strong></summary>
<br />

<p align="center">
  <img src="assets/showcase/studio-header-dual-gpu.png" alt="Avatar-Anything Studio Header with Dual-GPU Telemetry and Top-Right 7-Language Switcher" width="960" /><br />
  <sub>Rebranded <strong>Avatar-Anything - 3D Character Pipeline Studio</strong> with live Dual-GPU telemetry, 12-clip motion editor, and auto-detecting 7-language selector in the top-right corner.</sub>
</p>

<p align="center">
  <img src="assets/showcase/studio-workspace.png" alt="Avatar-Anything Studio 3-Column Workspace" width="960" /><br />
  <sub>Interactive Liquid Glass WebGL2 Studio with project queue, 10-stage checklist, Blender roundtrip bar, and Three.js viewport.</sub>
</p>

<p align="center">
  <img src="assets/showcase/studio-export-animated.png" alt="Stage 09 Live Skeletal Playback" width="960" /><br />
  <sub>Stage 09 live playback of <code>attack (2.5s)</code> with one-click <code>.blend</code>, <code>.fbx</code>, and <code>.glb</code> export cards.</sub>
</p>

<p align="center">
  <img src="assets/showcase/characters-gallery-6.png" alt="6 Generated 2K PBR Characters" width="960" /><br />
  <sub>Six completed 2K PBR game characters generated end-to-end on local hardware.</sub>
</p>

</details>

---

## Dual-GPU (2 Cards) vs. Single-GPU (1 Card)

Avatar-Anything runs **the exact same 10-stage pipeline** on both single-GPU and dual-GPU rigs, automatically adapting parallelism and memory cleanup:

| Capability | Single-GPU (1× Card: 8–24 GB VRAM) | Dual-GPU (2× Cards: 48 GB+ VRAM) |
|---|---|---|
| **ComfyUI Workers** | 1 worker (`127.0.0.1:8189`) | 2 isolated workers (`:8189` GPU0 + `:8190` GPU1) |
| **Stage 02 + 03** | Sequential (Turnaround → VRAM flush → VecShape) | **Parallel:** Turnaround on GPU0 while VecShape runs on GPU1 |
| **Stage 06 PBR** | Sequential Albedo → Metallic/Roughness (`--lowvram`) | **Split-GPU Parallel:** Albedo (GPU0) + MR (GPU1) simultaneously, merged in 7 s |
| **Stage 08 Motion** | Runs sequentially with isolated prompt pre-encoder | **Background GPU1:** Generates 12 clips while GPU0 sculpts/textures |
| **Batch Queue** | 1 character at a time (unattended overnight queue) | Up to **2 concurrent characters** in parallel |
| **Typical Speed** | ~18–35 min (`1024 Fast`) / ~55 min (`1536 Hero`) | ~22 min (`1024 Fast`) / ~38–50 min (`1536 Hero` + 12 anims) |

---

## Minimum Requirements & GPU Profiles

### System Requirements

| Requirement | Minimum (Entry Local 3D) | Recommended (Full 10 Stages) | Workstation (Dual-GPU Batch) |
|---|---|---|---|
| **GPU (VRAM)** | NVIDIA **8 GB VRAM** (RTX 3060 Ti / 3070 / 4060) | NVIDIA **16–24 GB VRAM** (RTX 4060 Ti 16G / 4080 / 3090 / 4090) | **2× 24 GB VRAM** (2× RTX 3090 / 4090 / A6000) |
| **System RAM** | **16 GB RAM** (+ 32 GB pagefile/swap) | **32 GB RAM** (+ 32 GB pagefile/swap) | **64 GB RAM** (+ 64 GB pagefile) |
| **Free Disk Space** | **35 GB SSD** (core commercial models) | **75 GB NVMe SSD** (full 10-stage models + caches) | **120 GB+ NVMe SSD** (multi-character batch runs) |
| **OS & Software** | Windows 10/11 or Linux · Python 3.11/3.12 · Git · **Blender 4.2 LTS** · Node 20+ (optional UI dev) | Same + CUDA 12.4–12.8 | Same + Dual PCIe CUDA GPUs |

> **Apple Silicon (M2/M3/M4 32 GB+) or 8 GB Laptop?** Use `--profile apple_or_remote` to run **Avatar-Anything Studio**, **Blender 4.2**, and the **16-tool MCP Server** locally while pointing ComfyUI to local MPS or any remote GPU worker (`--remote-comfy-url http://<gpu-box>:8189`, e.g., RunPod / Vast.ai / LAN workstation)!

### Hardware Profiles (Auto-Selected by Installer)

| Profile ID | Hardware Examples | VRAM | Direct3D / PBR | Enabled Stages & Flags |
|---|---|---:|---|---|
| `dual_48gb` | 2× RTX 3090 / 4090 / A6000 | 48 GB+ | `1536 Hero` / 2K PBR | All 10 stages, Dual-GPU parallel workers (`:8189` + `:8190`) |
| `single_24gb` | RTX 3090 / 4090 / 5090 / A5000 | 24–32 GB | `1536 Hero` / 2K PBR | All 10 stages sequentially with INT8 / FP8 / Q4_0 GGUF |
| `single_16gb` | RTX 4060 Ti 16G / 4070 Ti S / 4080 / 5080 | 16 GB | `1024 Fast` / 2K PBR | Full pipeline with `--lowvram --cache-none` + FLUX.2 Klein 4B (`Apache-2.0`) |
| `single_12gb` | RTX 3060 12G / 4070 / 4070 S / 5070 | 12 GB | Coarse+Retopo / 1K PBR | Stages 01, 02, 03, 05, 05b, 06 (1K), 07, 09 (`--lowvram --cpu-vae`) |
| `single_8gb` | RTX 3060 Ti / 3070 / 4060 | 8 GB | Core 3D + Rig | Stages 01, 03, 05b Face Retopo, 07 Auto-Rig, 09 Export (`--novram --cpu-vae`) |
| `apple_or_remote` | Apple M2/M3/M4 or Remote RunPod/Vast.ai | Unified / Remote | Remote GPU driven | Local Studio + Blender + MCP connected to remote ComfyUI API |

---

## How to Install & Run Locally

### 1. One-Command Install (Auto-Detects Your GPU!)

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex
```

**Linux / macOS (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash
```

The interactive wizard (`installer/setup_avatar_anything.py`) automatically:
1. Detects your NVIDIA GPU(s), VRAM, and Blender 4.2 installation.
2. Lets you pick or override your **GPU Profile** (`8 GB` → `Dual 48 GB+` or `Remote`).
3. Lets you choose your **License Compliance Track** (`commercial_safe` Apache-2.0/MIT vs `full_research`) **before** cloning ComfyUI or downloading any external model weights separately.
4. Generates `pipeline_config.json` and ready-to-click launch scripts (`start_avatar_anything.bat` / `./start_avatar_anything.sh`).

### 2. Launch Studio Locally

```bash
# Windows
.\start_avatar_anything.bat

# Linux / macOS
./start_avatar_anything.sh
```

Then open **`http://127.0.0.1:8765`** in your browser:
- The UI **automatically detects your system language** (`English`, `简体中文`, `Polski`, `Deutsch`, `Français`, `Português`, `हिन्दी`) and lets you switch anytime from the **top-right corner**!
- Click **Start Workers** (or launch `start_comfyui_gpu0` / `start_comfyui_gpu1`), enter a character prompt, choose **Step by step** or **Full-Auto**, and watch every stage stream live in Three.js!

### 3. Connect Any AI Coding Agent (16 MCP Tools)

Point Claude Code, Cursor, Antigravity, Windsurf, or Codex to the live Studio server:

```json
{
  "mcpServers": {
    "avatar-anything": {
      "url": "http://127.0.0.1:8765/mcp"
    }
  }
}
```

Full MCP guide: [`mcp/CONNECT_ANY_AI.md`](mcp/CONNECT_ANY_AI.md).

---

## The 10-Stage Flow & Verified Timings

Measured on a real completed run (`Rycerz_Knight`, `1536 Hero`, 12 animation clips, 2× RTX 3090):

| Stage | Name | External Engine / Model (Downloaded Separately) | Real Timing | Output Artifact |
|---|---|---|---:|---|
| **01** | Concept Art | Qwen-Image 2512 *(Apache-2.0)* or Qwen-Image 2.1 *(Research)* | `128.6s` | Front T-pose / A-pose PNG |
| **02** | Turnaround Views | Qwen-Image-Edit 2511 + Lightning + Multiple-Angles LoRA | `890.0s` | Left, Back, Right orthogonal PNGs |
| **03** | Coarse 3D Mesh | VecShape INT8 *(MIT)* *(runs in parallel on GPU1)* | `77.0s` | Coarse `.glb` volume |
| **04** | High-Poly Sculpt | Direct3D-V3 Multiview `1024` or `1536` *(MIT)* | `1213.0s` | Multi-million-tri `.glb` |
| **05** | Watertight Cleanup | WTiVo Watertight Voxel + LODTailor Trimmer | `70.9s` | Manifold watertight `.glb` |
| **05b** | Character Retopo | **Face-Priority CuMesh + Blender 4.2** or LATO.2 *(MIT)* | `36.1s` | Clean ~10k-vert game mesh `.glb` |
| **06** | 2K PBR Texturing | UltraTex + FLUX.2 Klein 4B *(Apache-2.0)* / 9B *(Research)* | `386.6s` | 2K Albedo + Metallic/Roughness `.glb` |
| **07** | Auto-Rig & Skin | SkinTokens INT8 *(MIT)* (65-bone humanoid skeleton) | `94.6s` | Rigged & skinned `.glb` |
| **08** | Text-to-Motion | Optional HY-Motion 1.0 *(Research, non-EU/UK/KR)* or FBX/BVH | `293.5s` | 12 skeletal motion clips (`.fbx`) |
| **09** | Game-Ready Export | **Custom Blender 4.2 Retargeter + 2K Normal Map Baker** | `34.1s` | Final `.glb` + `.fbx` + `.blend` |

---

## Licensing, Copyright & Flow-Only Architecture

**We only own the orchestration flow — never third-party models.**

- **Avatar-Anything Flow (`runner/`, `mcp/`, `scripts/`, `installer/`, `workflows_api/`, `docs/`)**: Licensed under **[Apache License 2.0](LICENSE)** (`NOTICE` included).
- **Bundled Liquid Glass UI (`runner/ui/src/components/liquid-glass/`)**: Copyright Bilal Gursen, **MIT License**.
- **External Engines & AI Models**: Downloaded separately by the user under their respective upstream licenses. Read the full audit in **[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)**.

> [!IMPORTANT]
> **Commercial & Regional Compliance:**
> - **Commercial-Safe Track (`--track commercial_safe`)**: Apache-2.0 & MIT models only (`Qwen-Image 2512`, `Qwen-Image-Edit 2511`, `VecShape`, `Direct3D`, `FLUX.2 Klein 4B`, `SkinTokens`, `BiRefNet`). Safe for commercial games and EU/UK/KR developers.
> - **Research Track Warnings**: `FLUX.2 [klein] 9B` (FLUX Non-Commercial) and `Qwen-Image 2.1` (Research) are **non-commercial**. Tencent `HY-Motion 1.0` and `Hunyuan3D-2.1` are explicitly **excluded in the EU, UK, and South Korea** — import Mixamo / BVH / custom FBX motions directly into Stage 09 instead!

---

## Community, Contributing & Sponsorships

**Avatar-Anything is 100% open to community contributors and sponsors!**

- **Contribute Code, GPU Profiles, Models, or Translations:** Read [`CONTRIBUTING.md`](CONTRIBUTING.md) — PRs for AMD ROCm, Apple Silicon MPS, Unity/Unreal/Godot bridges, and new languages are especially welcome!
- **Buy Me a Coffee / Stripe Support:** [konradhanus.github.io/avatar-anything/#support](https://konradhanus.github.io/avatar-anything/#support)
- **GitHub Sponsors:** [github.com/sponsors/konradhanus](https://github.com/sponsors/konradhanus)
- **Sponsor Tiers (Silver / Gold / Platinum):** Add your logo in 30 seconds via [`sponsors.json`](sponsors.json) — see [`SPONSORS.md`](SPONSORS.md).
- **Ecosystem & Open-Source Monetization Research:** [`docs/MONETIZATION_AND_ECOSYSTEM.md`](docs/MONETIZATION_AND_ECOSYSTEM.md).

---

<div align="center">
  <sub>Created by <a href="https://github.com/konradhanus">Konrad Hanus</a> · Licensed under <a href="LICENSE">Apache-2.0</a> · Built for the open-source 3D &amp; game-dev community.</sub>
</div>
