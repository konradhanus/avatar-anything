# Third-Party Licenses & Legal Boundaries

> **Disclaimer:** This document is a technical licensing audit prepared to help developers and studios understand copyright boundaries and upstream license obligations. It is **not** formal legal advice — consult a qualified attorney before shipping commercial products.

---

## 1. What Avatar Anything Owns vs. What Belongs to Third Parties

**Avatar Anything** (`konradhanus/avatar-anything`) is a **flow-only orchestration repository** licensed under the **Apache License 2.0**.

| Layer | Included in this Repo? | Copyright Owner | License |
|---|---|---|---|
| Pipeline runner (`runner/server.py`, `runner/mcp_http.py`), MCP server (`mcp/`), Blender retargeting/retopo scripts (`scripts/`), GPU installer (`installer/`), API workflow JSON templates (`workflows_api/`), documentation & brand assets | **Yes** | Konrad Hanus & Contributors | **Apache-2.0** |
| Liquid Glass WebGL2 UI primitives (`runner/ui/src/components/liquid-glass/`) | **Yes** (with notice) | Bilal Gursen (`bilalgursen/liquid-glass`) | **MIT** |
| External inference servers (`ComfyUI`), custom nodes, Blender binaries, and AI model weights (`.safetensors`, `.gguf`, `.ckpt`) | **NO — Downloaded Separately** | Respective upstream authors & labs | Each component's own upstream license (see tables below) |

### Why "Flow-Only + Separate Download" Protects Everyone

1. **Zero Unauthorized Redistribution:** No third-party model weights, GPL code, or non-commercial checkpoints are committed or distributed by this repository.
2. **Clean Process Boundary (GPL-3.0 Compliance):** Avatar Anything communicates with `ComfyUI` (GPL-3.0) strictly over HTTP/WebSocket APIs, and invokes `Blender` (GPL-3.0) strictly as an external subprocess CLI. Under FSF guidance, invoking independent programs over network sockets or CLI arguments creates an aggregate system rather than a combined derivative work — so the orchestrator can remain Apache-2.0 while ComfyUI and Blender remain GPL-3.0.
3. **Output Ownership:** 3D assets (`.glb`, `.fbx`, `.blend`) exported by Blender are **not** subject to Blender's GPL-3.0 license. However, your rights to use AI-generated assets commercially **do** depend on the licenses of the specific AI model weights you choose in the installer!

---

## 2. Complete Component-by-Component License Audit

### A. AI Model Weights (Downloaded Separately by User)

| Stage | Model / Checkpoint | Upstream Author | Exact License | Commercial Use? | Modify / Redistribute? | Critical Restrictions / Notes |
|---|---|---|---|---|---|---|
| **01** | **Qwen-Image (Base / 2512)** | Alibaba / Qwen | **Apache-2.0** | **Yes** | Yes (keep Apache notice) | Recommended for **Commercial-Safe Track** |
| **01** | **Qwen-Image 2.1** *(Research Track)* | Alibaba / Qwen | **Qwen Research License** | **NO** | Restricted | Non-commercial / research evaluation only — skip for commercial games! |
| **01/02** | **Qwen2.5-VL-7B & Qwen3-8B** | Alibaba / Qwen | **Apache-2.0** | **Yes** | Yes | Permissive commercial-safe text/vision encoders |
| **02** | **Qwen-Image-Edit 2511** | Alibaba / Qwen | **Apache-2.0** | **Yes** | Yes | Commercial-safe multi-view editing |
| **02** | **Qwen-Image-Edit-2511-Lightning** | lightx2v | **Apache-2.0** | **Yes** | Yes | 4-step distilled LoRA |
| **02** | **Qwen-Image-Edit-2511-Multiple-Angles-LoRA** | fal / community | Verify HF model card | Check upstream | Check upstream | Always review upstream HF card before commercial release |
| **03** | **VecShape INT8** | DreamTechAI | **MIT** | **Yes** | Yes (keep copyright) | Permissive coarse 3D latent diffusion |
| **04** | **Direct3D-S2 / Direct3D-V3** | DreamTechAI | **MIT** | **Yes** | Yes (keep copyright) | Permissive high-resolution 3D refinement |
| **04** | **TRELLIS.2** *(optional fallback)* | Microsoft | **MIT** | **Yes** | Yes | Permissive 3D generator |
| **05b** | **LATO.2** *(optional AI retopo)* | LoHhhha / LATO.2 | **MIT** | **Yes** | Yes | Paired with Meta DINOv2 (**Apache-2.0**) |
| **06** | **FLUX.2 [klein] 4B Base** | Black Forest Labs | **Apache-2.0** | **Yes** | Yes | Recommended for **Commercial-Safe Track** & 12–16 GB GPUs! |
| **06** | **FLUX.2 [klein] 9B** *(Research Track)* | Black Forest Labs | **FLUX Non-Commercial** | **NO** *(unless BFL license bought)* | Non-commercial only | Do NOT ship commercial assets baked with 9B without a BFL commercial agreement! |
| **06** | **UltraTex (Core)** | UltraTex Authors | **MIT** (parts Apache-2.0) | **Yes** | Yes | Multi-view PBR surface baking |
| **06** | **BiRefNet** | ZhengPeng7 | **MIT** | **Yes** | Yes | Background removal |
| **07** | **SkinTokens / UniRig** | VAST-AI-Research | **MIT** | **Yes** | Yes | Permissive auto-rigging & skin weights |
| **08** | **CLIP ViT-Large-Patch14** | OpenAI | **MIT** | **Yes** | Yes | Motion text conditioning |
| **08** | **HY-Motion 1.0** *(Research Track)* | Tencent | **Tencent HY-Motion 1.0 Community License** | **Restricted** | Restricted | **CRITICAL:** Explicitly **NOT licensed in the European Union (EU), United Kingdom (UK), or South Korea**! Also imposes MAU commercial caps. Disabled by default on Commercial-Safe Track! |
| **Alt** | **Hunyuan3D-2.1** *(not required)* | Tencent | **Tencent Hunyuan 3D 2.1 Community License** | **Restricted** | Restricted | **CRITICAL:** Also **excluded in EU, UK, and South Korea**. Not required by Avatar Anything. |

---

### B. External Tools & ComfyUI Nodes (Downloaded Separately by User)

| Component | Upstream Repository | License | How Avatar Anything Interacts | Commercial Use of Generated Assets? |
|---|---|---|---|---|
| **ComfyUI** | `comfyanonymous/ComfyUI` | **GPL-3.0** | External localhost HTTP/WS API (`:8189` / `:8190`) | **Yes** (outputs are not GPL) |
| **Blender 4.2 LTS** | `blender.org` | **GPL-3.0** | External CLI subprocess (`blender --background`) | **Yes** (exported `.glb`/`.fbx`/`.blend` are 100% yours) |
| **ComfyUI-GGUF** | `city96/ComfyUI-GGUF` | **Apache-2.0** | ComfyUI node | **Yes** |
| **VecShape-ComfyUI-nodes** | `Mstafa-awad/VecShape-ComfyUI-nodes` | **MIT** | ComfyUI node | **Yes** |
| **ComfyUI-Direct3D-V3** | Mostafa Awad (`@MostAadTech`) | **MIT** | ComfyUI node | **Yes** |
| **ComfyUI-SkinTokens** | `Aero-Ex/ComfyUI-SkinTokens` | **MIT** | ComfyUI node | **Yes** |
| **WTiVo-FastMergeByDistance** | `Mstafa-awad/WTiVo-FastMergeByDistance` | **MIT** | ComfyUI node | **Yes** |
| **ComfyUI-Mesh-Quad-Reconstruct** | `Mstafa-awad/ComfyUI-Mesh-Quad-Reconstruct` | **MIT** | ComfyUI node | **Yes** |
| **ComfyUI-KJNodes** | `kijai/ComfyUI-KJNodes` | **GPL-3.0** | ComfyUI node | **Yes** (if modifying node code itself, GPL-3.0 applies to the node) |
| **ComfyUI-Memory-Cleaner** | `Mstafa-awad/ComfyUI-Memory-Cleaner` | **GPL-3.0** | ComfyUI node | **Yes** |
| **WTiVo-WatertightVoxel-ComfyuiNode** | `Mstafa-awad/WTiVo-WatertightVoxel-ComfyuiNode` | **GPL-3.0** | ComfyUI node | **Yes** |
| **LODTailor-The-Mesh-Trimmer / Bake-Forger** | `Mstafa-awad/LODTailor-*` | **GPL-3.0** | ComfyUI node | **Yes** |
| **UltraTex-ComfyUI-nodes** | `Mstafa-awad/UltraTex-ComfyUI-nodes` | **GPL-3.0** | ComfyUI node | **Yes** |
| **ComfyUI-LATO2** | `sakalond/ComfyUI-LATO2` | **GPL-3.0** | External CLI / ComfyUI node | **Yes** |
| **mcp-for-blender** | `ahujasid/mcp-for-blender` | **GPL-3.0** | Optional TCP socket (`:9876`) | **Yes** |
| **ComfyUI-HyMotion** | `Aero-Ex/ComfyUI-HyMotion` | **No LICENSE file found** | Optional Research Track only | **Caution:** All rights reserved by default until upstream adds a license; never vendor or redistribute! |

---

## 3. Practical Rules: What You CAN and CANNOT Do

### What You CAN Do Safely
- Use, fork, modify, and build commercial workflows around **Avatar Anything's Apache-2.0 orchestration flow**.
- Ship commercial games, Unity/Unreal/Godot characters, and studio pipelines when using the **Commercial-Safe Track** (`Qwen-Image 2512` / `Qwen-Image-Edit 2511` Apache-2.0 + `VecShape` MIT + `Direct3D-S2/V3` MIT + `Blender Face-Priority Retopo` + `FLUX.2 Klein 4B` Apache-2.0 + `SkinTokens` MIT + your own/licensed BVH/FBX animations).
- Sell commercial consulting, custom studio integrations, Unity/Unreal importer plugins, or hosted cloud wrappers around your **own** Apache-2.0 orchestration code (provided any cloud backend only executes commercially licensed model weights!).
- Accept sponsorships, donations (Stripe / Buy Me a Coffee / GitHub Sponsors), and commercial support retainers for maintaining `avatar-anything`.

### What You CANNOT Do
- **Do NOT bundle or re-upload** third-party model weights (`.safetensors`, `.gguf`, `.ckpt`) or third-party repositories inside `avatar-anything`.
- **Do NOT claim copyright** over upstream models, ComfyUI, Blender, or custom nodes — always credit upstream authors.
- **Do NOT ship commercial assets** generated using `FLUX.2 [klein] 9B` or `Qwen-Image 2.1` unless you purchase/obtain a commercial license from Black Forest Labs / Alibaba.
- **Do NOT use Tencent's `HY-Motion 1.0` or `Hunyuan3D-2.1` in the EU, UK, or South Korea** (the Tencent Community License explicitly excludes those jurisdictions) — use Mixamo, Rokoko, Bandai Namco/CMU BVH mocap, or Apache/MIT motion models instead!
- **Do NOT statically link GPL-3.0 code** (`ComfyUI`, `Blender`, `UltraTex-ComfyUI-nodes`) directly into a closed-source binary — always keep them as separate processes communicating over HTTP/CLI/TCP.
