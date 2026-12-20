<div align="center">

<a href="https://konradhanus.github.io/avatar-anything/">
  <img src="../../assets/brand/banner.png" alt="Avatar Anything — Pipeline IA local de création de personnages 3D animés" width="900" />
</a>

<p>
  <strong>Transformez un simple prompt texte en un personnage 3D prêt pour le jeu vidéo — retopologisé, texturé PBR 2K, riggé et animé — 100 % en local sur votre GPU.</strong><br />
  <em>Flux d'orchestration en 10 étapes · Parallélisme Dual-GPU · Studio WebGL · Aller-retour Blender 4.2 · Serveur MCP natif (16 outils)</em>
</p>

<p>
  <sub>
    <a href="../../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.pl.md">Polski</a> ·
    <a href="README.de.md">Deutsch</a> ·
    <strong>Français</strong> ·
    <a href="README.pt-BR.md">Português</a> ·
    <a href="README.hi.md">हिन्दी</a>
  </sub>
</p>

</div>

---

## Résultats réels obtenus en local

<table>
  <tr>
    <td width="50%" align="center">
      <img src="../../assets/showcase/pipeline-stages.gif" alt="Évolution sur 10 étapes" width="100%" /><br />
      <sub><strong>Évolution en 10 étapes</strong> — Concept → Turnaround → Maillage 3D → Direct3D-V3 1536 → Watertight → Retopo visage → PBR 2K → Rig → Mouvement → GLB/FBX</sub>
    </td>
    <td width="50%" align="center">
      <img src="../../assets/showcase/knight-animation.gif" alt="Animation 3D en temps réel" width="100%" /><br />
      <sub><strong>Export étape 09 prêt pour le jeu</strong> — 19 980 triangles · 65 os · PBR 2K + Normal Map bakée · 12 animations squelettiques</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="../../assets/showcase/pipeline-stages-grid.png" alt="Vue des 10 étapes du pipeline" width="900" />
</p>

---

## Points clés

- **Dépôt « Flow-Only » respectueux des droits d'auteur :** Ce dépôt contient uniquement l'orchestrateur, l'interface Studio, le serveur MCP, les scripts Blender et l'installateur (**Apache-2.0**). `ComfyUI`, les nœuds tiers, `Blender` et les poids des modèles IA sont téléchargés **séparément** sous leurs licences respectives.
- **Installation en une commande avec sélection du GPU (8 Go à 48 Go+ VRAM) :** Détecte automatiquement vos cartes graphiques (ou vous laisse sélectionner votre profil) afin d'ajuster la quantification, les drapeaux VRAM et l'exécution Dual-GPU.
- **Choix du profil de licence (conforme UE) :** Choisissez le profil **Commercial-Safe** (uniquement des modèles **Apache-2.0 / MIT**, conformes à l'UE) ou le profil **Research** avant tout téléchargement.
- **Serveur MCP natif (16 outils) :** Connectez Claude Code, Cursor, Antigravity ou Codex sur `http://127.0.0.1:8765/mcp` pour piloter le pipeline avec votre agent IA.

---

## Installation en une commande

**Windows (PowerShell) :**
```powershell
irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex
```

**Linux / macOS (Bash) :**
```bash
curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash
```

---

## Licences et Soutien

- **Licence du flux Avatar Anything :** [Apache-2.0](../../LICENSE)
- **Audit complet des licences tierces :** [THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md) *(Attention en UE/UK/KR : `HY-Motion 1.0` de Tencent exclut l'UE — utilisez `--track commercial_safe` et importez vos animations Mixamo/BVH/FBX à l'étape 09).*
- **Soutenir le projet / Devenir Sponsor :** [Site officiel & Stripe / Buy Me a Coffee](https://konradhanus.github.io/avatar-anything/#support) · [SPONSORS.md](../../SPONSORS.md)
