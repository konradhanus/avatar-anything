<div align="center">

<a href="https://konradhanus.github.io/avatar-anything/">
  <img src="../../assets/brand/banner.png" alt="Avatar Anything — Pipeline local de IA para personagens 3D animados" width="900" />
</a>

<p>
  <strong>Transforme um único prompt de texto em um personagem 3D pronto para jogos — com retopologia limpa, texturas PBR 2K, rig e animações — 100% local na sua GPU.</strong><br />
  <em>Fluxo de 10 etapas · Paralelismo Dual-GPU · Studio WebGL · Roundtrip Blender 4.2 · Servidor MCP nativo (16 ferramentas)</em>
</p>

<p>
  <sub>
    <a href="../../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.pl.md">Polski</a> ·
    <a href="README.de.md">Deutsch</a> ·
    <a href="README.fr.md">Français</a> ·
    <strong>Português</strong> ·
    <a href="README.hi.md">हिन्दी</a>
  </sub>
</p>

</div>

---

## Resultados Reais Gerados Localmente

<table>
  <tr>
    <td width="50%" align="center">
      <img src="../../assets/showcase/pipeline-stages.gif" alt="Evolução em 10 etapas" width="100%" /><br />
      <sub><strong>Evolução em 10 etapas</strong> — Conceito → Turnaround → Malha 3D → Direct3D-V3 1536 → Watertight → Retopo Facial → PBR 2K → Rig → Animação → GLB/FBX</sub>
    </td>
    <td width="50%" align="center">
      <img src="../../assets/showcase/knight-animation.gif" alt="Animação 3D em tempo real do cavaleiro" width="100%" /><br />
      <sub><strong>Exportação Etapa 09</strong> — 19.980 triângulos · 65 ossos · PBR 2K + Normal Map · 12 animações esqueléticas</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="../../assets/showcase/pipeline-stages-grid.png" alt="Grade completa das 10 etapas" width="900" />
</p>

---

## Por que usar o Avatar Anything?

- **Apenas Fluxo (Direitos Autorais Limpos):** Este repositório contém somente o código original de orquestração, Studio UI, servidor MCP, scripts Blender e instalador (**Apache-2.0**). Todas as ferramentas externas (`ComfyUI`, custom nodes, `Blender`) e pesos de modelos de IA são baixados **separadamente** sob suas licenças originais.
- **Instalador em 1 Comando com Seletor de GPU (8 GB a 48 GB+ VRAM):** Detecta automaticamente sua(s) placa(s) de vídeo (ou permite selecionar manualmente) e configura quantização, modo `--lowvram` e execução Dual-GPU.
- **Seletor de Trilha de Licença:** Escolha entre a trilha **Commercial-Safe** (apenas modelos **Apache-2.0 / MIT**, segura para jogos comerciais) ou a trilha **Research**.
- **Integração MCP Nativa (16 ferramentas):** Conecte Claude Code, Cursor, Antigravity ou Codex em `http://127.0.0.1:8765/mcp` para criar personagens em colaboração ao vivo com IA.

---

## Instalação em Um Comando

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex
```

**Linux / macOS (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash
```

---

## Licenciamento e Patrocínio

- **Licença do Fluxo Avatar Anything:** [Apache-2.0](../../LICENSE)
- **Auditoria Completa de Licenças de Terceiros:** [THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md)
- **Apoie o Projeto (Stripe / Buy Me a Coffee / GitHub Sponsors):** [Site Oficial](https://konradhanus.github.io/avatar-anything/#support) · [SPONSORS.md](../../SPONSORS.md)
