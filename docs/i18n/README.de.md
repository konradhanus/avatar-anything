<div align="center">

<a href="https://konradhanus.github.io/avatar-anything/">
  <img src="../../assets/brand/banner.png" alt="Avatar Anything — Lokale Open-Source KI 3D-Charakter-Pipeline" width="900" />
</a>

<p>
  <strong>Verwandle einen Text-Prompt in einen geriggten, 2K-PBR-texturierten und animierten Game-Ready-3D-Charakter — 100 % lokal auf deiner GPU.</strong><br />
  <em>10-Stufen-Workflow · Dual-GPU-Parallelisierung · Interaktives Web-Studio · Blender 4.2 Roundtrip · Nativer MCP-Server (16 Tools)</em>
</p>

<p>
  <sub>
    <a href="../../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.pl.md">Polski</a> ·
    <strong>Deutsch</strong> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.pt-BR.md">Português</a> ·
    <a href="README.hi.md">हिन्दी</a>
  </sub>
</p>

</div>

---

## Echte Ergebnisse aus der lokalen Pipeline

<table>
  <tr>
    <td width="50%" align="center">
      <img src="../../assets/showcase/pipeline-stages.gif" alt="10-Stufen-Charakterentwicklung" width="100%" /><br />
      <sub><strong>10-Stufen-Entwicklung</strong> — Konzept → Turnaround → Coarse 3D → 1536 Sculpt → Watertight → Face-Retopo → 2K PBR → Rig → Motion → GLB/FBX</sub>
    </td>
    <td width="50%" align="center">
      <img src="../../assets/showcase/knight-animation.gif" alt="Animierter 3D-Ritter" width="100%" /><br />
      <sub><strong>Stufe 09 Game-Export</strong> — 19.980 Tris · 65 Knochen · 2K PBR + Baked Normal Map · 12 Skelett-Animationen</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="../../assets/showcase/pipeline-stages-grid.png" alt="Alle 10 Pipeline-Stufen im Überblick" width="900" />
</p>

---

## Highlights

- **Reiner Orchestrierungs-Flow (Urheberrechtlich sauber):** Dieses Repository enthält ausschließlich den eigenen Orchestrierungscode, die Studio-Oberfläche, den MCP-Server, Blender-Skripte und JSON-Workflows (**Apache-2.0**). Externe Tools (`ComfyUI`, Custom Nodes, `Blender`) und KI-Modellgewichte werden **separat** unter ihren jeweiligen Upstream-Lizenzen heruntergeladen.
- **GPU-erkennender Ein-Befehl-Installer (8 GB – 48 GB+ VRAM):** Erkennt deine Grafikkarte(n) beim Start automatisch oder lässt dich dein Profil frei wählen — inklusive Quantisierung, `--lowvram`-Optionen und Dual-GPU-Aufteilung.
- **Lizenz-Track-Auswahl (EU-konform):** Wähle vor dem Download zwischen dem **Commercial-Safe Track** (nur Apache-2.0 / MIT-Modelle — sicher für kommerzielle Spiele & EU-Nutzer) oder dem **Research Track**.
- **Native MCP-Integration (16 Tools):** Verbinde Claude Code, Cursor, Antigravity oder Codex über `http://127.0.0.1:8765/mcp` für Live-Zusammenarbeit direkt im Studio.

---

## Ein-Befehl-Installation

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex
```

**Linux / macOS (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash
```

---

## Lizenzprüfung & Sponsoring

- **Flow-Lizenz:** [Apache-2.0](../../LICENSE)
- **Vollständige Drittanbieter-Lizenzübersicht:** [THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md) *(Wichtiger Hinweis für EU/UK/KR: Tencent `HY-Motion 1.0` ist in der EU ausgeschlossen — nutze `--track commercial_safe` und importiere Mixamo/BVH/FBX-Clips direkt in Stufe 09).*
- **Unterstützen & Sponsor werden:** [Website & Stripe / Buy Me a Coffee](https://konradhanus.github.io/avatar-anything/#support) · [SPONSORS.md](../../SPONSORS.md)
