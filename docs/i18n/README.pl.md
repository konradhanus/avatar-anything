<div align="center">

<a href="https://konradhanus.github.io/avatar-anything/">
  <img src="../../assets/brand/banner.png" alt="Avatar Anything — Lokalny pipeline AI do tworzenia animowanych postaci 3D" width="900" />
</a>

<p>
  <strong>Zamień jeden opis tekstowy w gotową do gry, oteksturowaną (2K PBR), zriggowaną i zanimowaną postać 3D — w 100% lokalnie na Twojej karcie graficznej.</strong><br />
  <em>10-etapowy przepływ (Flow) · Dual-GPU · Studio WebGL 3D · Roundtrip Blender 4.2 · Natywny serwer MCP (16 narzędzi)</em>
</p>

<p>
  <sub>
    <a href="../../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <strong>Polski</strong> ·
    <a href="README.de.md">Deutsch</a> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.pt-BR.md">Português</a> ·
    <a href="README.hi.md">हिन्दी</a>
  </sub>
</p>

</div>

---

## Prawdziwe rezultaty z lokalnego uruchomienia

Wszystkie zrzuty ekranu i animacje poniżej zostały nagrane bezpośrednio z działającego **Avatar Anything Studio** (zero chmury, zero makiet).

<table>
  <tr>
    <td width="50%" align="center">
      <img src="../../assets/showcase/pipeline-stages.gif" alt="Ewolucja postaci przez 10 etapów" width="100%" /><br />
      <sub><strong>Ewolucja przez 10 etapów</strong> — Koncept → Turnaround → Siatka 3D → Direct3D-V3 1536 → Watertight → Retopo twarzy → 2K PBR → Rig → Animacje → GLB/FBX</sub>
    </td>
    <td width="50%" align="center">
      <img src="../../assets/showcase/knight-animation.gif" alt="Animacja 3D gotowego rycerza" width="100%" /><br />
      <sub><strong>Gotowy eksport (Etap 09)</strong> — 19 980 trójkątów · 65 kości · 2K PBR + wypalona mapa normalnych · 12 animacji szkieletowych</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="../../assets/showcase/pipeline-stages-grid.png" alt="Wszystkie 10 etapów pipeline" width="900" /><br />
  <sub>Wszystkie 10 etapów dla postaci <code>Rycerz_Knight</code> wraz z realnymi czasami na 2× RTX 3090 (48 GB VRAM).</sub>
</p>

<p align="center">
  <img src="../../assets/showcase/studio-export-animated.png" alt="Studio UI na etapie 09" width="900" /><br />
  <sub>Widok Studio WebGL na etapie 09 z odtwarzaną animacją <code>attack (2.5s)</code> oraz gotowymi plikami <code>.blend</code>, <code>.fbx</code> i <code>.glb</code>.</sub>
</p>

---

## Dlaczego Avatar Anything?

- **Tylko Flow (czyste prawa autorskie):** Repozytorium zawiera wyłącznie autorski kod orkiestracji, interfejs Studio, serwer MCP, skrypty Blendera, instalator oraz szablony workflow JSON na licencji **Apache-2.0**. Wszystkie zewnętrzne repozytoria (`ComfyUI`, nody, `Blender`) oraz wagi modeli AI pobierane są **osobno** bezpośrednio od autorów na ich własnych licencjach.
- **Inteligentny instalator z wyborem karty graficznej (8 GB – 48 GB+ VRAM):** Przy uruchomieniu automatycznie wykrywa Twoje GPU (albo pozwala ręcznie wybrać profil karty) i dobiera kwantyzację (`INT8` / `FP8` / `GGUF Q4`), flagi pamięci VRAM oraz równoległą pracę Dual-GPU.
- **Wybór ścieżki licencyjnej przed pobraniem modeli:**
  - **Ścieżka komercyjna (`commercial_safe`)** — wyłącznie modele **Apache-2.0 / MIT** (`Qwen-Image 2512`, `Qwen-Image-Edit 2511`, `VecShape`, `Direct3D`, `FLUX.2 Klein 4B`, `SkinTokens`), w 100% bezpieczna komercyjnie oraz w **Polsce / UE**!
  - **Ścieżka badawcza (`full_research`)** — dla celów prywatnych i testowych (uwaga: `FLUX.2 Klein 9B` i `Qwen-Image 2.1` są niekomercyjne, a `HY-Motion 1.0` od Tencent jest wyłączony z licencji na terenie **UE, UK i Korei Południowej**!).
- **Współpraca z dowolnym AI (16 narzędzi MCP):** Podłącz Claude Code, Cursor, Antigravity, Windsurf lub Codex pod `http://127.0.0.1:8765/mcp` i twórz postacie razem z AI na żywo!

---

## Instalacja jedną komendą

### Windows (PowerShell)
```powershell
irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex
```

### Linux / macOS (Bash)
```bash
curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash
```

---

## Profile kart graficznych

| Profil | Przykładowe GPU | VRAM | Możliwości w pipeline |
|---|---|---:|---|
| `dual_48gb` | 2× RTX 3090 / 4090 / A6000 | 48 GB+ | Pełne 10 etapów równolegle na 2 kartach (etap 02+03, split-GPU 06b+06c PBR, 2 zadania naraz) |
| `single_24gb` | RTX 3090 / 4090 / 5090 | 24–32 GB | Pełne 10 etapów sekwencyjnie (`1536 Hero` + 2K PBR) |
| `single_16gb` | RTX 4060 Ti 16G / 4070 Ti S / 4080 / 5080 | 16 GB | Direct3D `1024` + FLUX.2 Klein 4B (`Apache-2.0`) + automatyczne czyszczenie VRAM |
| `single_12gb` | RTX 3060 12G / 4070 / 5070 | 12 GB | `--lowvram --cpu-vae`, etapy 01, 02, 03, 05, 05b, 06 (1K PBR), 07, 09 |
| `single_8gb` | RTX 3060 Ti / 3070 / 4060 | 8 GB | Lekki rdzeń 3D + retopologia w Blenderze + auto-rig SkinTokens + eksport GLB/FBX |
| `apple_or_remote` | Apple Silicon M2–M4 lub zdalny serwer GPU | Unified / Zdalne | Lokalne Studio + Blender + MCP połączone z lokalnym MPS lub zdalnym ComfyUI (np. RunPod/Vast.ai) |

---

## Licencje, Prawa Autorskie i Wsparcie

- **Licencja Avatar Anything (Flow):** [Apache-2.0](../../LICENSE) + [NOTICE](../../NOTICE)
- **Szczegółowy audyt licencji wszystkich modeli i narzędzi (co wolno, a czego nie wolno):** [THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md)
- **Analiza ekosystemu `*-anything` i strategii monetyzacji:** [MONETIZATION_AND_ECOSYSTEM.md](../MONETIZATION_AND_ECOSYSTEM.md)
- **Postaw kawę / Zostań sponsorem (Stripe / Buy Me a Coffee / GitHub Sponsors):** [konradhanus.github.io/avatar-anything/#support](https://konradhanus.github.io/avatar-anything/#support) · [SPONSORS.md](../../SPONSORS.md)
