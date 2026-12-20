<div align="center">

<a href="https://konradhanus.github.io/avatar-anything/">
  <img src="../../assets/brand/banner.png" alt="Avatar Anything — 本地开源 AI 3D 角色生产管线" width="900" />
</a>

<p>
  <strong>一句话提示词，100% 本地 GPU 生成带骨骼绑定、2K PBR 材质、多动作动画的游戏级 3D 角色。</strong><br />
  <em>10 阶段自动化工作流 · 双卡并行 · Web 交互式工作室 · Blender 4.2 双向同步 · 原生 MCP 服务器（16 个工具）</em>
</p>

<p>
  <sub>
    <a href="../../README.md">English</a> ·
    <strong>简体中文</strong> ·
    <a href="README.pl.md">Polski</a> ·
    <a href="README.de.md">Deutsch</a> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.pt-BR.md">Português</a> ·
    <a href="README.hi.md">हिन्दी</a>
  </sub>
</p>

</div>

---

## 实测效果展示（100% 本地生成）

<table>
  <tr>
    <td width="50%" align="center">
      <img src="../../assets/showcase/pipeline-stages.gif" alt="10阶段角色生成演变" width="100%" /><br />
      <sub><strong>10 阶段全流程演变</strong>：概念图 → 多视图 → 粗模 → 1536 精雕 → 水密清理 → 面部优先重拓扑 → 2K PBR → 自动绑定 → 动作生成 → GLB/FBX 导出</sub>
    </td>
    <td width="50%" align="center">
      <img src="../../assets/showcase/knight-animation.gif" alt="骑士角色实时3D骨骼动画" width="100%" /><br />
      <sub><strong>第 09 阶段游戏级成品</strong>：19,980 三角面 · 65 根骨骼 · 2K PBR 与烘焙法线贴图 · 12 组骨骼动画</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="../../assets/showcase/pipeline-stages-grid.png" alt="10阶段对比总览" width="900" />
</p>

---

## 核心特色

- **纯工作流编排架构（零版权风险）：** 本仓库仅包含编排引擎、Web Studio 界面、MCP 服务器、Blender 重拓扑/重定向脚本和硬件安装向导（**Apache-2.0** 协议）。ComfyUI、自定义节点与 AI 模型权重均由用户在本地按各自上游许可证**单独下载**。
- **硬件自适应一键安装（8 GB – 48 GB+ 显存）：** 启动时自动检测您的显卡型号与显存（或手动选择显卡档位），自动匹配量化精度（`INT8` / `FP8` / `Q4_0 GGUF`）、显存清理参数与双卡并行策略。
- **许可证合规轨道选择：** 安装前可自由选择 **商用安全轨道**（仅使用 Apache-2.0 / MIT 模型，避免非商用权重与地区限制）或 **科研全功能轨道**。
- **人机协同 MCP 协议（16 个工具）：** 同时支持浏览器可视化操作（`http://127.0.0.1:8765`）与 Claude Code / Cursor / Antigravity / Codex 实时调用（`http://127.0.0.1:8765/mcp`）。

---

## 一键安装

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex
```

**Linux / macOS (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash
```

---

## 显卡档位推荐

| 档位 ID | 典型显卡 | 显存 | 推荐配置 |
|---|---|---:|---|
| `dual_48gb` | 双卡 RTX 3090 / 4090 / A6000 | 48 GB+ | 全 10 阶段双卡并行（阶段 02+03 并行、06b+06c 分卡烘焙 PBR、后台 GPU1 跑动作） |
| `single_24gb` | RTX 3090 / 4090 / 5090 | 24–32 GB | 单卡顺序执行完整 10 阶段（`1536 Hero` + 2K PBR） |
| `single_16gb` | RTX 4060 Ti 16G / 4070 Ti S / 4080 / 5080 | 16 GB | `--lowvram` + Direct3D `1024` + FLUX.2 Klein 4B（Apache-2.0） |
| `single_12gb` | RTX 3060 12G / 4070 / 5070 | 12 GB | `--lowvram --cpu-vae`，粗模 + 面部重拓扑 + 1K PBR + 自动绑定 |
| `single_8gb` | RTX 3060 Ti / 3070 / 4060 | 8 GB | 轻量核心几何 + Blender 重拓扑 + SkinTokens 绑定 + 导出 |
| `apple_or_remote` | Apple M2/M3/M4 或云端 GPU (RunPod/Vast.ai) | 统一内存 / 远程 | 本地运行 Studio 界面与 Blender，远程连接 ComfyUI API |

---

## 许可证说明与赞助支持

- **本仓库编排代码：** [Apache License 2.0](../../LICENSE)
- **第三方模型与节点完整许可清单：** 请查阅 [THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md)（特别注意：`FLUX.2 Klein 9B` 与 `Qwen-Image 2.1` 为非商用协议；腾讯 `HY-Motion 1.0` 在欧盟、英国与韩国受地区限制，商用项目请选择 `--track commercial_safe`）。
- **支持与赞助（Buy Me a Coffee / Stripe / GitHub Sponsors）：** [官网赞助页面](https://konradhanus.github.io/avatar-anything/#support) · [SPONSORS.md](../../SPONSORS.md)
