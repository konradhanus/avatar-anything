(() => {
  'use strict';

  const STAGES = [
    {
      num: '01',
      title: '01 Concept Art',
      tool: 'Qwen Image (128.6 s)',
      img: './assets/stage-01.jpg',
      desc: 'Generates a clean front T-pose or A-pose character sheet tailored for multi-view 3D reconstruction.',
    },
    {
      num: '02',
      title: '02 Turnaround Views',
      tool: 'Qwen Edit 2511 + Angles LoRA (890.0 s)',
      img: './assets/stage-02.jpg',
      desc: 'Synthesizes consistent left, back, and right orthogonal views using 4-step Lightning acceleration.',
    },
    {
      num: '03',
      title: '03 Coarse 3D Mesh',
      tool: 'VecShape INT8 (77.0 s)',
      img: './assets/stage-03.jpg',
      desc: 'Reconstructs the initial 3D character volume in parallel on GPU 1 while turnaround views render on GPU 0.',
    },
    {
      num: '04',
      title: '04 High-Poly Sculpt',
      tool: 'Direct3D-V3 1536 Hero (1213.0 s)',
      img: './assets/stage-04.jpg',
      desc: 'Refines armor bevels, folds, straps, and facial proportions from all four turnaround angles.',
    },
    {
      num: '05',
      title: '05 Watertight Cleanup',
      tool: 'WTiVo + LODTailor (70.9 s)',
      img: './assets/stage-05.jpg',
      desc: 'Removes internal floaters and seals holes into a clean manifold shell ready for retopology.',
    },
    {
      num: '05b',
      title: '05b Face-Priority Retopo',
      tool: 'CuMesh GPU + Blender 4.2 (36.1 s)',
      img: './assets/stage-05b.jpg',
      desc: 'Builds a clean 10,000-vertex game mesh with higher polygon density reserved for eyelids, nose, and lips.',
    },
    {
      num: '06',
      title: '06 2K PBR Texturing',
      tool: 'UltraTex + FLUX.2 Split-GPU (386.6 s)',
      img: './assets/stage-06.jpg',
      desc: 'Generates Albedo on GPU 0 and Metallic/Roughness on GPU 1 simultaneously, then bakes a 2K PBR GLB in 7 s.',
    },
    {
      num: '07',
      title: '07 Auto-Rig and Skin',
      tool: 'SkinTokens INT8 (94.6 s)',
      img: './assets/stage-07.jpg',
      desc: 'Predicts a 65-bone humanoid skeleton and skinning weights with zero manual joint placement.',
    },
    {
      num: '08',
      title: '08 Text-to-Motion',
      tool: 'HY-Motion / FBX Import (293.5 s)',
      img: './assets/stage-08.jpg',
      desc: 'Produces or imports twelve skeletal motions (idle, walk, jog, attack, block, death) with disk-cached prompts.',
    },
    {
      num: '09',
      title: '09 Game-Ready Export',
      tool: 'Blender 4.2 Normal Bake + Retarget (34.1 s)',
      img: './assets/stage-09.jpg',
      desc: 'Bakes 2K high-poly Normal Maps, polishes skin weights, applies Swing+Twist retargeting, and exports GLB, FBX, and BLEND.',
    },
  ];

  const GPU_PROFILES = {
    dual_48gb: {
      label: 'Dual GPU 48 GB+',
      examples: '2x RTX 3090, 2x RTX 4090, 2x A6000',
      stagesComm: '9 parallel stages (Dual-GPU)',
      stagesRes: 'All 10 stages (Dual-GPU)',
      quality: 'Direct3D 1536 Hero, 2K PBR',
      notes: 'Runs GPU 0 and GPU 1 workers in parallel for turnaround + coarse 3D, split Albedo/MR PBR, and concurrent jobs.',
    },
    single_24gb: {
      label: '24 GB VRAM',
      examples: 'RTX 3090, RTX 4090, RTX 5090',
      stagesComm: '9 sequential stages',
      stagesRes: 'All 10 stages sequentially',
      quality: 'Direct3D 1536 Hero, 2K PBR',
      notes: 'Runs the complete pipeline sequentially using INT8, FP8, and Q4_0 GGUF quantized checkpoints.',
    },
    single_16gb: {
      label: '16 GB VRAM',
      examples: 'RTX 4060 Ti 16 GB, 4080, 5080',
      stagesComm: '9 commercial stages',
      stagesRes: 'All 10 stages (--lowvram)',
      quality: 'Direct3D 1024, 2K PBR',
      notes: 'Uses Direct3D-V3 1024 mode, FLUX.2 Klein 4B (Apache 2.0), and automatic VRAM flushes between stages.',
    },
    single_12gb: {
      label: '12 GB VRAM',
      examples: 'RTX 3060 12 GB, 4070, 5070',
      stagesComm: '7 core stages (--cpu-vae)',
      stagesRes: '8 stages (--lowvram)',
      quality: 'Coarse + Face Retopo, 1K PBR',
      notes: 'Skips 1536 multiview refine by default and offloads VAE decoding to system RAM for stability.',
    },
    single_8gb: {
      label: '8 GB VRAM',
      examples: 'RTX 3060 Ti, RTX 3070, RTX 4060',
      stagesComm: '5 core local stages',
      stagesRes: '5 core local stages',
      quality: 'VecShape + Face Retopo + Rig',
      notes: 'Generates concept, coarse 3D, Blender retopo, auto-rig, and export locally; optional remote GPU for PBR.',
    },
    apple_or_remote: {
      label: 'Mac / Remote GPU',
      examples: 'Apple M2/M3/M4 or RunPod / Vast.ai',
      stagesComm: 'Local Studio + Remote Worker',
      stagesRes: 'Local Studio + Remote Worker',
      quality: 'Configured by remote GPU',
      notes: 'Runs Studio UI, MCP Server, and Blender 4.2 locally while connecting to local MPS or any remote ComfyUI URL.',
    },
  };

  const I18N = {
    en: {
      nav_stages: 'Steps',
      nav_examples: 'Examples',
      nav_install: 'GPU Setup',
      nav_licenses: 'Licenses',
      nav_support: 'Community',
      hero_title: 'Text to rigged 3D avatars, locally.',
      hero_lead: 'Ten open stages turn one prompt into an animated game character.',
      cta_install: 'Install locally',
      cta_github: 'View repository',
      btn_pause: 'Pause motion',
      btn_play: 'Play motion',
      stat_unit: 'local stages',
      stat_title: 'Flow-only repo, zero cloud lock-in.',
      stat_body: 'Avatar-Anything ships the Apache 2.0 orchestration flow only. External engines and models install separately.',
      stages_title: 'Step-by-step from prompt to game mesh.',
      stages_lead: 'Measured on dual RTX 3090 GPUs. Click any stage to inspect real output.',
      studio_title: 'Built inside Avatar-Anything Studio.',
      studio_lead: 'Liquid Glass UI in 7 languages, Blender 4.2 roundtrip, and 16 MCP tools.',
      install_title: 'One card or two, configured automatically.',
      install_lead: 'Pick your GPU memory and license track. Minimum 8 GB VRAM, 16 GB RAM.',
      track_comm: 'Commercial-Safe (Apache-2.0 / MIT)',
      track_res: 'Full Research (Non-Commercial)',
      btn_copy: 'Copy command',
      lic_title: 'Clear ownership for every layer.',
      lic_lead: 'Apache 2.0 flow only; external tools keep their licenses.',
      support_title: 'Open to community and sponsors.',
      support_lead: 'Contribute GPU profiles or back development via Stripe and GitHub Sponsors.',
      btn_coffee: 'Buy Coffee ($5)',
      btn_gh_sponsor: 'GitHub Sponsors',
      btn_contribute: 'Contribute PR',
      roster_title: 'Sponsors',
      footer_statement: 'One local flow, built with the community.',
    },
    zh: {
      nav_stages: '管线步骤',
      nav_examples: '实测案例',
      nav_install: '显卡安装',
      nav_licenses: '开源许可',
      nav_support: '社区赞助',
      hero_title: '本地 GPU 一键生成可动画 3D 角色。',
      hero_lead: '十个开源阶段，在本地将一句话提示词转化为带 2K PBR 材质与骨骼动画的游戏角色。',
      cta_install: '本地安装',
      cta_github: '查看仓库',
      btn_pause: '暂停动画',
      btn_play: '播放动画',
      stat_unit: '个本地阶段',
      stat_title: '零云端锁定，完全掌控工作流。',
      stat_body: 'Avatar Anything 仅以 Apache 2.0 发布编排流代码。外部引擎与模型权重均在您的设备上按原许可证单独下载。',
      stages_title: '十个实测阶段，全程可追溯。',
      stages_lead: '双卡 RTX 3090 实测数据。点击任意阶段即可查看真实 3D 输出截图。',
      studio_title: '可视化操作或由任意 AI 代理驱动。',
      studio_lead: '内置 Three.js 视口、Blender 4.2 双向同步与 16 个 MCP 工具，本地实时协同。',
      install_title: '按您的显卡显存自动匹配方案。',
      install_lead: '选择显存档位与合规轨道，安装脚本自动检测 NVIDIA 显卡并生成最佳配置。',
      track_comm: '商用安全轨道 (Apache-2.0 / MIT)',
      track_res: '科研全功能轨道 (非商用)',
      btn_copy: '复制安装命令',
      lic_title: '每一层的版权与许可边界清晰透明。',
      lic_lead: '编排流采用 Apache 2.0 许可，第三方工具与权重完全保留原作者许可协议。',
      support_title: '支持本地开源 3D 工具生态。',
      support_lead: '通过 Stripe 请喝杯咖啡，或在 sponsors.json 中认领创始赞助席位。',
      btn_coffee: '请喝杯咖啡 ($5)',
      btn_gh_sponsor: 'GitHub Sponsors',
      btn_contribute: '提交 PR 参与共建',
      roster_title: '赞助商与工作室支持者',
      footer_statement: '一套本地编排流，每个模型遵循各自许可。',
    },
    pl: {
      nav_stages: 'Krok po kroku',
      nav_examples: 'Przykłady',
      nav_install: 'Instalacja GPU',
      nav_licenses: 'Licencje',
      nav_support: 'Społeczność',
      hero_title: 'Od tekstu do animowanej postaci 3D lokalnie.',
      hero_lead: 'Dziesięć otwartych etapów zamienia jeden opis w oteksturowaną, zriggowaną postać 3D na Twoim GPU.',
      cta_install: 'Zainstaluj lokalnie',
      cta_github: 'Zobacz repozytorium',
      btn_pause: 'Wstrzymaj ruch',
      btn_play: 'Odtwórz ruch',
      stat_unit: 'lokalnych etapów',
      stat_title: 'Zero chmury, pełna kontrola nad flow.',
      stat_body: 'Avatar Anything udostępnia wyłącznie warstwę orkiestracji na licencji Apache 2.0. Zewnętrzne narzędzia i wagi modeli pobierane są osobno.',
      stages_title: 'Jeden prompt przez dziesięć zweryfikowanych etapów.',
      stages_lead: 'Zmierzone na postaci Rycerz_Knight na dwóch RTX 3090. Kliknij dowolny etap, aby zobaczyć realny wynik.',
      studio_title: 'Pracuj w Studio lub z dowolnym agentem AI.',
      studio_lead: 'Podgląd 3D w Three.js, roundtrip z Blenderem 4.2 oraz 16 narzędzi MCP współdzielonych na żywo.',
      install_title: 'Dopasuj pipeline do swojej karty graficznej.',
      install_lead: 'Wybierz ilość pamięci VRAM i ścieżkę licencyjną. Instalator sam wykryje karty NVIDIA i dobierze parametry.',
      track_comm: 'Ścieżka komercyjna (Apache-2.0 / MIT)',
      track_res: 'Ścieżka badawcza (Niekomercyjna)',
      btn_copy: 'Kopiuj komendę',
      lic_title: 'Jasne prawa autorskie na każdej warstwie.',
      lic_lead: 'Flow jest na licencji Apache 2.0, natomiast zewnętrzne silniki i modele zachowują oryginalne licencje autorów.',
      support_title: 'Wesprzyj rozwój lokalnego 3D open source.',
      support_lead: 'Postaw kawę przez Stripe albo dodaj swoje logo jako sponsor w pliku sponsors.json.',
      btn_coffee: 'Postaw kawę ($5)',
      btn_gh_sponsor: 'GitHub Sponsors',
      btn_contribute: 'Wyślij PR / Rozwijaj',
      roster_title: 'Sponsorzy i Partnerzy',
      footer_statement: 'Jeden lokalny flow, każdy model na własnej licencji.',
    },
    de: {
      nav_stages: 'Schritte',
      nav_examples: 'Beispiele',
      nav_install: 'GPU-Setup',
      nav_licenses: 'Lizenzen',
      nav_support: 'Community',
      hero_title: 'Vom Text zum animierten 3D-Avatar, lokal.',
      hero_lead: 'Zehn offene Stufen verwandeln einen Prompt auf deiner GPU in einen texturierten, geriggten Spielcharakter.',
      cta_install: 'Lokal installieren',
      cta_github: 'Repository ansehen',
      btn_pause: 'Bewegung pausieren',
      btn_play: 'Bewegung abspielen',
      stat_unit: 'lokale Stufen',
      stat_title: 'Kein Cloud-Zwang, volle Flow-Kontrolle.',
      stat_body: 'Avatar Anything umfasst nur den Apache-2.0-Orchestrierungsflow. Externe Engines und Gewichte werden separat geladen.',
      stages_title: 'Ein Prompt durch zehn verifizierte Stufen.',
      stages_lead: 'Gemessen an Rycerz_Knight auf zwei RTX 3090 GPUs. Wähle eine Stufe für das echte Ergebnis.',
      studio_title: 'Visuell im Studio oder per KI-Agent steuern.',
      studio_lead: 'Live-Three.js-Viewport, Blender-4.2-Roundtrip und 16 MCP-Tools in Echtzeit über localhost.',
      install_title: 'Pass die Pipeline an deine GPU an.',
      install_lead: 'Wähle VRAM-Klasse und Lizenz-Track. Der Installer erkennt NVIDIA-Karten automatisch.',
      track_comm: 'Kommerziell sicher (Apache-2.0 / MIT)',
      track_res: 'Forschungs-Track (Nicht-kommerziell)',
      btn_copy: 'Befehl kopieren',
      lic_title: 'Klare Rechte für jede Schicht.',
      lic_lead: 'Der Flow steht unter Apache 2.0; externe Modelle und Tools bleiben unter ihren Upstream-Lizenzen.',
      support_title: 'Unterstütze lokales Open-Source-3D.',
      support_lead: 'Spende per Stripe Buy Me a Coffee oder sichere dir einen Sponsorenplatz in sponsors.json.',
      btn_coffee: 'Kaffee ausgeben ($5)',
      btn_gh_sponsor: 'GitHub Sponsors',
      btn_contribute: 'PR beitragen',
      roster_title: 'Sponsoren und Partner',
      footer_statement: 'Ein lokaler Flow, jedes Modell unter eigener Lizenz.',
    },
    fr: {
      nav_stages: 'Étapes',
      nav_examples: 'Exemples',
      nav_install: 'Config GPU',
      nav_licenses: 'Licences',
      nav_support: 'Communauté',
      hero_title: 'Du texte au personnage 3D animé, en local.',
      hero_lead: 'Dix étapes ouvertes transforment un prompt en personnage de jeu texturé et riggé sur votre GPU.',
      cta_install: 'Installer en local',
      cta_github: 'Voir le dépôt',
      btn_pause: 'Mettre en pause',
      btn_play: 'Lire le mouvement',
      stat_unit: 'étapes locales',
      stat_title: 'Zéro cloud imposé, contrôle total du flux.',
      stat_body: 'Avatar Anything ne contient que le flux Apache 2.0. Les moteurs externes et les modèles sont téléchargés séparément.',
      stages_title: 'Un prompt à travers dix étapes vérifiées.',
      stages_lead: 'Mesuré sur Rycerz_Knight avec deux RTX 3090. Cliquez sur une étape pour inspecter le rendu réel.',
      studio_title: 'Pilotez-le en visuel ou via un agent IA.',
      studio_lead: 'Viewport Three.js en direct, aller-retour Blender 4.2 et 16 outils MCP partagés sur localhost.',
      install_title: 'Adaptez le pipeline à votre GPU.',
      install_lead: 'Choisissez votre palier VRAM et votre profil de licence. L’installeur détecte vos cartes NVIDIA.',
      track_comm: 'Usage commercial (Apache-2.0 / MIT)',
      track_res: 'Recherche complète (Non commercial)',
      btn_copy: 'Copier la commande',
      lic_title: 'Des droits clairs à chaque couche.',
      lic_lead: 'Le flux est sous Apache 2.0 tandis que chaque outil et modèle conserve sa licence d’origine.',
      support_title: 'Soutenez les outils 3D open source locaux.',
      support_lead: 'Offrez un café via Stripe ou réservez un emplacement sponsor dans sponsors.json.',
      btn_coffee: 'Offrir un café (5 $)',
      btn_gh_sponsor: 'GitHub Sponsors',
      btn_contribute: 'Contribuer (PR)',
      roster_title: 'Sponsors et partenaires',
      footer_statement: 'Un flux local, chaque modèle sous sa propre licence.',
    },
    pt: {
      nav_stages: 'Etapas',
      nav_examples: 'Exemplos',
      nav_install: 'Setup GPU',
      nav_licenses: 'Licenças',
      nav_support: 'Comunidade',
      hero_title: 'Do texto ao avatar 3D animado, localmente.',
      hero_lead: 'Dez etapas abertas transformam um prompt em personagem texturizado e animado na sua própria GPU.',
      cta_install: 'Instalar localmente',
      cta_github: 'Ver repositório',
      btn_pause: 'Pausar movimento',
      btn_play: 'Reproduzir',
      stat_unit: 'etapas locais',
      stat_title: 'Zero nuvem obrigatória, controle total do fluxo.',
      stat_body: 'Avatar Anything contém apenas o fluxo de orquestração Apache 2.0. Modelos e motores externos são baixados separadamente.',
      stages_title: 'Um prompt em dez etapas verificadas.',
      stages_lead: 'Medido em Rycerz_Knight com duas RTX 3090. Selecione qualquer etapa para inspecionar o resultado real.',
      studio_title: 'Controle visualmente ou por qualquer agente IA.',
      studio_lead: 'Viewport Three.js ao vivo, roundtrip Blender 4.2 e 16 ferramentas MCP em tempo real.',
      install_title: 'Ajuste o pipeline para a sua GPU.',
      install_lead: 'Escolha seu nível de VRAM e trilha de licença. O instalador detecta placas NVIDIA automaticamente.',
      track_comm: 'Comercial seguro (Apache-2.0 / MIT)',
      track_res: 'Pesquisa completa (Não comercial)',
      btn_copy: 'Copiar comando',
      lic_title: 'Direitos claros em cada camada.',
      lic_lead: 'Você tem licença Apache 2.0 para o fluxo enquanto ferramentas externas seguem suas licenças originais.',
      support_title: 'Apoie ferramentas 3D open source locais.',
      support_lead: 'Contribua via Stripe Buy Me a Coffee ou garanta uma vaga de patrocinador em sponsors.json.',
      btn_coffee: 'Pagar um café ($5)',
      btn_gh_sponsor: 'GitHub Sponsors',
      btn_contribute: 'Contribuir (PR)',
      roster_title: 'Patrocinadores e estúdios',
      footer_statement: 'Um fluxo local, cada modelo sob sua própria licença.',
    },
    hi: {
      nav_stages: 'चरण',
      nav_examples: 'उदाहरण',
      nav_install: 'GPU सेटअप',
      nav_licenses: 'लाइसेंस',
      nav_support: 'समुदाय',
      hero_title: 'टेक्स्ट से एनिमेटेड 3D अवतार, पूरी तरह लोकल।',
      hero_lead: 'दस ओपन चरण एक टेक्स्ट प्रॉम्प्ट को आपके GPU पर टेक्सचर्ड और एनिमेटेड गेम कैरेक्टर में बदलते हैं।',
      cta_install: 'लोकल इंस्टॉल करें',
      cta_github: 'रिपॉजिटरी देखें',
      btn_pause: 'मोशन रोकें',
      btn_play: 'मोशन चलाएं',
      stat_unit: 'लोकल चरण',
      stat_title: 'कोई क्लाउड बाध्यता नहीं, पूरा नियंत्रण।',
      stat_body: 'Avatar Anything केवल Apache 2.0 ऑर्केस्ट्रेशन फ्लो रखता है। बाहरी इंजन और मॉडल वेट्स अलग से डाउनलोड होते हैं।',
      stages_title: 'एक प्रॉम्प्ट, दस प्रमाणित चरण।',
      stages_lead: 'दो RTX 3090 GPU पर Rycerz_Knight के वास्तविक परिणाम। किसी भी चरण पर क्लिक करके आउटपुट देखें।',
      studio_title: 'विजुअल स्टूडियो या किसी भी AI एजेंट से चलाएं।',
      studio_lead: 'लाइव Three.js व्यूपोर्ट, Blender 4.2 राउंडट्रिप और 16 MCP टूल्स एक ही लोकल सर्वर पर।',
      install_title: 'अपने GPU के अनुसार पाइपलाइन चुनें।',
      install_lead: 'अपना VRAM स्तर और लाइसेंस ट्रैक चुनें। इंस्टॉलर स्वतः NVIDIA कार्ड पहचान कर सेटिंग चुनता है।',
      track_comm: 'कमर्शियल-सेफ (Apache-2.0 / MIT)',
      track_res: 'रिसर्च ट्रैक (गैर-व्यावसायिक)',
      btn_copy: 'कमांड कॉपी करें',
      lic_title: 'हर परत के लिए स्पष्ट कॉपीराइट।',
      lic_lead: 'फ्लो Apache 2.0 के अंतर्गत है, जबकि बाहरी मॉडल अपने मूल लाइसेंस के अधीन रहते हैं।',
      support_title: 'लोकल ओपन-सोर्स 3D टूल्स का समर्थन करें।',
      support_lead: 'Stripe Buy Me a Coffee से सहयोग करें या sponsors.json में स्पॉन्सर स्लॉट लें।',
      btn_coffee: 'कॉफी सपोर्ट ($5)',
      btn_gh_sponsor: 'GitHub Sponsors',
      btn_contribute: 'योगदान करें (PR)',
      roster_title: 'स्पॉन्सर और समर्थक',
      footer_statement: 'एक लोकल फ्लो, हर मॉडल अपने मूल लाइसेंस पर।',
    },
  };

  // Auto-detect browser language + manual override
  function detectSiteLang() {
    try {
      const saved = localStorage.getItem('avatar_anything_site_lang');
      if (saved && saved in I18N) return saved;
    } catch {}
    const list = [...(navigator.languages || []), navigator.language].filter(Boolean);
    for (const raw of list) {
      const lc = raw.toLowerCase();
      if (lc.startsWith('zh')) return 'zh';
      if (lc.startsWith('pl')) return 'pl';
      if (lc.startsWith('de')) return 'de';
      if (lc.startsWith('fr')) return 'fr';
      if (lc.startsWith('pt')) return 'pt';
      if (lc.startsWith('hi')) return 'hi';
      if (lc.startsWith('en')) return 'en';
    }
    return 'en';
  }

  // State
  let currentLang = detectSiteLang();
  let animPaused = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let currentHeroAnimated = true;
  let selectedGpu = 'single_16gb';
  let selectedTrack = 'commercial_safe';
  let selectedOs = 'win';
  let sponsorConfig = null;

  const heroImg = document.getElementById('hero-visual');
  const heroCap = document.getElementById('hero-caption');
  const toggleAnimBtn = document.getElementById('toggle-anim');

  function applyHeroAnimState() {
    if (!heroImg || !toggleAnimBtn) return;
    const dict = I18N[currentLang] || I18N.en;
    if (currentHeroAnimated) {
      heroImg.src = animPaused ? './assets/knight-animation-poster.jpg' : './assets/knight-animation.webp';
      toggleAnimBtn.hidden = false;
      toggleAnimBtn.setAttribute('aria-pressed', String(animPaused));
      toggleAnimBtn.textContent = animPaused ? dict.btn_play : dict.btn_pause;
    } else {
      toggleAnimBtn.hidden = true;
    }
  }

  if (toggleAnimBtn) {
    toggleAnimBtn.addEventListener('click', () => {
      animPaused = !animPaused;
      applyHeroAnimState();
    });
  }

  document.querySelectorAll('.filmstrip__btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.filmstrip__btn').forEach((b) => b.setAttribute('aria-pressed', 'false'));
      btn.setAttribute('aria-pressed', 'true');
      const src = btn.getAttribute('data-hero-src') || './assets/knight-animation.webp';
      const cap = btn.getAttribute('data-hero-cap') || '';
      currentHeroAnimated = src.endsWith('.webp');
      if (heroCap) heroCap.textContent = cap;
      if (currentHeroAnimated) {
        applyHeroAnimState();
      } else if (heroImg) {
        heroImg.src = src;
        if (toggleAnimBtn) toggleAnimBtn.hidden = true;
      }
    });
  });

  // 10-Stage Night Log switcher
  const stageImg = document.getElementById('stage-preview-img');
  const stageTitle = document.getElementById('stage-preview-title');
  const stageTool = document.getElementById('stage-preview-tool');
  const stageDesc = document.getElementById('stage-preview-desc');
  const stageMeter = document.getElementById('stage-meter');

  document.querySelectorAll('.stage-trigger').forEach((btn) => {
    btn.addEventListener('click', () => {
      const idx = Number(btn.getAttribute('data-stage-idx') || 0);
      const st = STAGES[idx] || STAGES[0];
      document.querySelectorAll('.stage-trigger').forEach((b) => b.setAttribute('aria-pressed', 'false'));
      btn.setAttribute('aria-pressed', 'true');
      if (stageImg) stageImg.src = st.img;
      if (stageTitle) stageTitle.textContent = st.title;
      if (stageTool) stageTool.textContent = st.tool;
      if (stageDesc) stageDesc.textContent = st.desc;
      if (stageMeter) stageMeter.style.transform = `scaleX(${((idx + 1) / STAGES.length).toFixed(2)})`;
    });
  });

  // GPU + License Recommender
  function renderGpuSelection() {
    const p = GPU_PROFILES[selectedGpu] || GPU_PROFILES.single_16gb;
    const isComm = selectedTrack === 'commercial_safe';
    const set = (id, text) => {
      const el = document.getElementById(id);
      if (el) el.textContent = text;
    };
    set('gpu-name', p.label);
    set('gpu-notes', p.notes);
    set('gpu-examples', p.examples);
    set('gpu-stages', isComm ? p.stagesComm : p.stagesRes);
    set('gpu-quality', p.quality);
    set('gpu-compliance', isComm ? 'Commercial and EU safe' : 'Research only (non-EU motion)');

    const installCmd =
      selectedOs === 'win'
        ? 'irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex'
        : 'curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash';
    const profileCmd = `python installer/setup_avatar_anything.py --profile ${selectedGpu} --track ${selectedTrack}`;
    set('install-cmd', installCmd);
    set('profile-cmd', profileCmd);
  }

  document.querySelectorAll('#gpu-buttons .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      selectedGpu = btn.getAttribute('data-gpu') || 'single_16gb';
      document.querySelectorAll('#gpu-buttons .seg-btn').forEach((b) => b.setAttribute('aria-pressed', 'false'));
      btn.setAttribute('aria-pressed', 'true');
      renderGpuSelection();
    });
  });

  document.querySelectorAll('#track-buttons .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      selectedTrack = btn.getAttribute('data-track') || 'commercial_safe';
      document.querySelectorAll('#track-buttons .seg-btn').forEach((b) => b.setAttribute('aria-pressed', 'false'));
      btn.setAttribute('aria-pressed', 'true');
      renderGpuSelection();
    });
  });

  document.querySelectorAll('[data-os]').forEach((btn) => {
    btn.addEventListener('click', () => {
      selectedOs = btn.getAttribute('data-os') || 'win';
      document.querySelectorAll('[data-os]').forEach((b) => b.setAttribute('aria-pressed', 'false'));
      btn.setAttribute('aria-pressed', 'true');
      renderGpuSelection();
    });
  });

  const copyBtn = document.getElementById('copy-cmd');
  const copyStatus = document.getElementById('copy-status');
  if (copyBtn) {
    copyBtn.addEventListener('click', async () => {
      const cmd = document.getElementById('install-cmd')?.textContent || '';
      try {
        await navigator.clipboard.writeText(cmd);
        if (copyStatus) copyStatus.textContent = 'Install command copied to clipboard.';
      } catch {
        if (copyStatus) copyStatus.textContent = 'Select the command above to copy it manually.';
      }
    });
  }

  // Sponsors & Stripe Payment Link integration (loaded from sponsors.json)
  async function loadSponsors() {
    try {
      const res = await fetch('./sponsors.json', { cache: 'no-store' });
      if (!res.ok) return;
      sponsorConfig = await res.json();
      const s = sponsorConfig.support || {};
      const liveLink = s.stripe_payment_link_coffee || s.buy_me_a_coffee_url || '';
      const ghBtn = document.getElementById('gh-sponsor-btn');
      if (ghBtn && s.github_sponsors_url) ghBtn.href = s.github_sponsors_url;

      const roster = sponsorConfig.sponsors || {};
      const all = [
        ...(roster.platinum || []).map((x) => ({ ...x, tier: 'Platinum' })),
        ...(roster.gold || []).map((x) => ({ ...x, tier: 'Gold' })),
        ...(roster.silver || []).map((x) => ({ ...x, tier: 'Silver' })),
      ];
      const wall = document.getElementById('sponsor-wall');
      if (wall && all.length > 0) {
        wall.innerHTML = '';
        all.forEach((sp) => {
          const a = document.createElement('a');
          a.className = 'sponsor-slot';
          a.href = sp.url || 'https://github.com/konradhanus/avatar-anything/blob/main/SPONSORS.md';
          a.target = '_blank';
          a.rel = 'noopener';
          a.innerHTML =
            `<span class="sponsor-slot__tier">${sp.tier}</span>` +
            `<span class="sponsor-slot__name">${sp.name}</span>` +
            `<span class="sponsor-slot__note">${sp.tagline || ''}</span>`;
          wall.appendChild(a);
        });
      }

      const coffeeBtn = document.getElementById('stripe-coffee-btn');
      const statusEl = document.getElementById('stripe-status');
      if (coffeeBtn) {
        coffeeBtn.addEventListener('click', () => {
          if (liveLink && /^https?:\/\//i.test(liveLink)) {
            window.open(liveLink, '_blank', 'noopener');
            return;
          }
          if (statusEl) {
            statusEl.textContent =
              'Direct Stripe Payment Link is not pasted yet. Paste your public buy.stripe.com link from Stripe Express (acct_1RKw6RR8hLbatFPj) into docs/sponsors.json, or support via GitHub Sponsors beside this button.';
          }
        });
      }
    } catch {
      // Static HTML fallback remains visible
    }
  }

  // Language switcher
  const langSelect = document.getElementById('lang-switcher');
  function applyLanguage(code) {
    currentLang = code in I18N ? code : 'en';
    document.documentElement.lang = currentLang === 'zh' ? 'zh-CN' : currentLang;
    if (langSelect) langSelect.value = currentLang;
    const dict = I18N[currentLang];
    document.querySelectorAll('[data-i18n]').forEach((el) => {
      const key = el.getAttribute('data-i18n');
      if (key && dict[key]) el.textContent = dict[key];
    });
    applyHeroAnimState();
  }

  if (langSelect) {
    langSelect.addEventListener('change', () => {
      const next = langSelect.value in I18N ? langSelect.value : 'en';
      try {
        localStorage.setItem('avatar_anything_site_lang', next);
      } catch {}
      applyLanguage(next);
    });
  }

  applyLanguage(currentLang);
  renderGpuSelection();
  loadSponsors();
})();
