import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

export type LangCode = 'en' | 'zh' | 'pl' | 'de' | 'fr' | 'pt' | 'hi'

export interface LanguageOption {
  code: LangCode
  nativeName: string
  short: string
}

export const SUPPORTED_LANGUAGES: LanguageOption[] = [
  { code: 'en', nativeName: 'English', short: 'EN' },
  { code: 'zh', nativeName: '简体中文', short: '中文' },
  { code: 'pl', nativeName: 'Polski', short: 'PL' },
  { code: 'de', nativeName: 'Deutsch', short: 'DE' },
  { code: 'fr', nativeName: 'Français', short: 'FR' },
  { code: 'pt', nativeName: 'Português', short: 'PT' },
  { code: 'hi', nativeName: 'हिन्दी', short: 'हिन्दी' },
]

const STORAGE_KEY = 'avatar_anything_lang'

export function detectSystemLanguage(): LangCode {
  try {
    const saved = localStorage.getItem(STORAGE_KEY) as LangCode | null
    if (saved && SUPPORTED_LANGUAGES.some((l) => l.code === saved)) {
      return saved
    }
  } catch {
    // ignore storage errors
  }

  const candidates =
    typeof navigator !== 'undefined'
      ? [...(navigator.languages || []), navigator.language].filter(Boolean)
      : []

  for (const raw of candidates) {
    const lc = raw.toLowerCase()
    if (lc.startsWith('zh')) return 'zh'
    if (lc.startsWith('pl')) return 'pl'
    if (lc.startsWith('de')) return 'de'
    if (lc.startsWith('fr')) return 'fr'
    if (lc.startsWith('pt')) return 'pt'
    if (lc.startsWith('hi')) return 'hi'
    if (lc.startsWith('en')) return 'en'
  }
  return 'en'
}

export interface TranslationDict {
  appTitle: string
  appSubtitle: string
  readiness: string
  startDualGpu: string
  startingDualGpuTitle: string
  startingDualGpuDesc: string
  startingBlenderTitle: string
  themeDark: string
  themeLight: string
  languageLabel: string
  queuePausedBadge: string
  queueAutoBadge: string
  queueRemaining: string
  queueNextUnit: string
  queueResume: string
  queuePauseAfter: string
  queueClear: string
  queueResumedToast: string
  queuePausedToast: string
  queuePausedDesc: string
  queueClearedToast: string
  close: string
  promptLabel: string
  promptPlaceholder: string
  charNameLabel: string
  randomSeedLabel: string
  poseLabel: string
  d3dLabel: string
  d3dFast: string
  d3dHero: string
  retopoLabel: string
  verticesLabel: string
  startPipeline: string
  startingPipeline: string
  modeStep: string
  modeAuto: string
  stopGpu: string
  stopSentToast: string
  projectsTitle: string
  refreshProjects: string
  newProjectBtn: string
  noProjects: string
  cloneToTpose: string
  poseAnimal: string
  stagesTitle: string
  selectAll: string
  clearAll: string
  checking: string
  stagePrefix: string
  livePreview: string
  compareTitle: string
  compareOpen: string
  compareClose: string
  rerun: string
  newSeed: string
  fromThisStage: string
  approveNext: string
  approving: string
  finishAuto: string
  download: string
  pauseBannerWait: string
  pauseBannerReady: string
  openInBlender: string
  openingBlender: string
  pullFromBlender: string
  pullingBlender: string
  copyForAi: string
  liveLogsTitle: string
  idleStatus: string
  readyToWork: string
  toastLess: string
  toastClear: string
  // Status badges
  statusPending: string
  statusQueued: string
  statusRunning: string
  statusWaiting: string
  statusDone: string
  statusError: string
  statusSkipped: string
  statusCancelled: string
  // Motions editor
  motionsTitle: string
  motionsCountOne: string
  motionsCountMany: string
  addMotion: string
  presetCivilian: string
  presetRts: string
  presetCombat: string
  generateMotions: string
  motionNamePlaceholder: string
  motionPromptPlaceholder: string
  motionLoopTitle: string
  motionOneShotTitle: string
  duplicateMotion: string
  deleteMotion: string
  // MCP dialog
  mcpTitle: string
  mcpDesc: string
  mcpHttpTitle: string
  mcpHttpApps: string
  mcpStdioTitle: string
  mcpStdioApps: string
  mcpCopied: string
  mcpCopyJson: string
  mcpToolsHeading: string
  mcpDone: string
  mcpCopiedToast: string
}

export const TRANSLATIONS: Record<LangCode, TranslationDict> = {
  en: {
    appTitle: 'Avatar-Anything - 3D Character Pipeline Studio',
    appSubtitle: 'Liquid Glass WebGL2 · 10-Stage Local AI Flow · Qwen + Direct3D-V3 + UltraTex + SkinTokens + Blender + MCP',
    readiness: 'Readiness',
    startDualGpu: 'Start Workers',
    startingDualGpuTitle: 'Starting GPU Workers',
    startingDualGpuDesc: 'Booting ComfyUI GPU0 (:8189) and GPU1 (:8190)...',
    startingBlenderTitle: 'Launching Blender 4.2',
    themeDark: 'Dark',
    themeLight: 'Light',
    languageLabel: 'Interface language',
    queuePausedBadge: 'QUEUE PAUSED',
    queueAutoBadge: 'AUTO QUEUE (1 BY 1)',
    queueRemaining: 'Queued jobs:',
    queueNextUnit: 'Next character:',
    queueResume: 'Resume queue',
    queuePauseAfter: 'Pause after current',
    queueClear: 'Clear queue',
    queueResumedToast: 'Automated queue resumed',
    queuePausedToast: 'Queue paused',
    queuePausedDesc: 'The current character will finish before pausing.',
    queueClearedToast: 'Cleared pending jobs from queue',
    close: 'Close',
    promptLabel: 'Character description (prompt)',
    promptPlaceholder: 'e.g. medieval armored knight in polished steel cuirass and crimson sash, stylized realistic game proportions, empty hands',
    charNameLabel: 'Character name',
    randomSeedLabel: 'Randomize seed',
    poseLabel: 'Starting pose (01-02)',
    d3dLabel: 'Direct3D-V3 (stage 04)',
    d3dFast: '1024 Fast',
    d3dHero: '1536 Hero',
    retopoLabel: 'Retopo engine (05b)',
    verticesLabel: 'Vertices',
    startPipeline: 'Run pipeline',
    startingPipeline: 'Starting...',
    modeStep: 'Step by step',
    modeAuto: 'Full-Auto',
    stopGpu: 'Stop',
    stopSentToast: 'Cancellation request sent',
    projectsTitle: 'Projects',
    refreshProjects: 'Refresh project list',
    newProjectBtn: 'New project (T-pose)',
    noProjects: 'No projects yet. Click "New project" or "Run pipeline".',
    cloneToTpose: 'Clone -> T-pose',
    poseAnimal: 'Creature',
    stagesTitle: 'Pipeline stages',
    selectAll: 'All',
    clearAll: 'Clear',
    checking: 'Checking...',
    stagePrefix: 'Stage',
    livePreview: 'Live preview',
    compareTitle: 'Split-Screen A / B Comparison',
    compareOpen: 'Compare A/B',
    compareClose: 'Close A/B',
    rerun: 'Rerun',
    newSeed: 'New seed',
    fromThisStage: 'From stage',
    approveNext: 'Approve & next',
    approving: 'Continuing...',
    finishAuto: 'Finish auto',
    download: 'Download',
    pauseBannerWait: 'Paused after {stage}: inspect the result, edit in Blender, or approve to continue to {next}.',
    pauseBannerReady: 'Stage {stage}: open model in Blender, pull edits back, or advance to the next stage.',
    openInBlender: 'Open in Blender',
    openingBlender: 'Opening...',
    pullFromBlender: 'Pull from Blender',
    pullingBlender: 'Pulling...',
    copyForAi: 'Copy for AI',
    liveLogsTitle: 'Live execution logs',
    idleStatus: 'Idle',
    readyToWork: 'Ready to generate.',
    toastLess: 'Collapse',
    toastClear: 'Clear',
    statusPending: 'waiting',
    statusQueued: 'queued',
    statusRunning: 'running',
    statusWaiting: 'approve',
    statusDone: 'done',
    statusError: 'error',
    statusSkipped: 'skipped',
    statusCancelled: 'cancelled',
    motionsTitle: 'Motions & animations (Stage 08)',
    motionsCountOne: '1 motion',
    motionsCountMany: '{n} motions',
    addMotion: 'Add motion',
    presetCivilian: 'Civilian / NPC (5)',
    presetRts: 'RTS Pack (5)',
    presetCombat: 'Combat (5)',
    generateMotions: 'Generate motions (08)',
    motionNamePlaceholder: 'e.g. walk',
    motionPromptPlaceholder: 'Describe motion in English, e.g. A character walks forward calmly...',
    motionLoopTitle: 'Auto-loop (seamless cyclic blend in stage 09)',
    motionOneShotTitle: 'One-shot animation',
    duplicateMotion: 'Duplicate motion',
    deleteMotion: 'Remove motion',
    mcpTitle: 'Collaborate with Any AI Agent (MCP Server)',
    mcpDesc: 'Claude Code, Cursor, Antigravity, Windsurf, or Codex shares this exact live window, projects, and GPU workers in real time.',
    mcpHttpTitle: '1. Streamable HTTP',
    mcpHttpApps: 'Claude Code, Cursor, Antigravity, Windsurf, VS Code',
    mcpStdioTitle: '2. Stdio (auto-start)',
    mcpStdioApps: 'Claude Desktop, Cursor, Antigravity, Codex CLI',
    mcpCopied: 'Copied',
    mcpCopyJson: 'Copy JSON',
    mcpToolsHeading: 'Available MCP tools',
    mcpDone: 'Done',
    mcpCopiedToast: 'MCP config copied',
  },
  zh: {
    appTitle: 'Avatar-Anything - 3D Character Pipeline Studio',
    appSubtitle: 'Liquid Glass WebGL2 · 10 阶段本地 AI 管线 · Qwen + Direct3D-V3 + UltraTex + SkinTokens + Blender + MCP',
    readiness: '就绪状态',
    startDualGpu: '启动计算节点',
    startingDualGpuTitle: '正在启动 GPU 节点',
    startingDualGpuDesc: '正在启动 ComfyUI GPU0 (:8189) 与 GPU1 (:8190)...',
    startingBlenderTitle: '正在启动 Blender 4.2',
    themeDark: '深色',
    themeLight: '浅色',
    languageLabel: '界面语言',
    queuePausedBadge: '队列已暂停',
    queueAutoBadge: '自动批处理队列',
    queueRemaining: '剩余任务:',
    queueNextUnit: '下一个角色:',
    queueResume: '继续队列',
    queuePauseAfter: '当前完成后暂停',
    queueClear: '清空队列',
    queueResumedToast: '已恢复自动队列',
    queuePausedToast: '队列已暂停',
    queuePausedDesc: '当前角色完成后将自动暂停。',
    queueClearedToast: '已清空等待中的队列任务',
    close: '关闭',
    promptLabel: '角色提示词 (Prompt)',
    promptPlaceholder: '例如：中世纪重甲骑士，抛光钢板胸甲与绯红腰带，写实游戏比例，双手空置',
    charNameLabel: '角色名称',
    randomSeedLabel: '随机种子',
    poseLabel: '起始姿态 (01-02)',
    d3dLabel: 'Direct3D-V3 (阶段 04)',
    d3dFast: '1024 快速',
    d3dHero: '1536 精细',
    retopoLabel: '重拓扑引擎 (05b)',
    verticesLabel: '顶点数',
    startPipeline: '启动管线',
    startingPipeline: '启动中...',
    modeStep: '逐步审批',
    modeAuto: '全自动',
    stopGpu: '停止',
    stopSentToast: '已发送停止请求',
    projectsTitle: '项目列表',
    refreshProjects: '刷新项目列表',
    newProjectBtn: '新建项目 (T-pose)',
    noProjects: '暂无项目，点击“新建项目”或“启动管线”开始生成。',
    cloneToTpose: '克隆 -> T-pose',
    poseAnimal: '生物',
    stagesTitle: '管线阶段',
    selectAll: '全选',
    clearAll: '清空',
    checking: '检查中...',
    stagePrefix: '阶段',
    livePreview: '实时预览',
    compareTitle: '分屏 A / B 对比',
    compareOpen: '对比 A/B',
    compareClose: '关闭对比',
    rerun: '重跑',
    newSeed: '换种子',
    fromThisStage: '从此阶段继续',
    approveNext: '批准并继续',
    approving: '继续中...',
    finishAuto: '自动完成剩余',
    download: '下载',
    pauseBannerWait: '已在阶段 {stage} 暂停：可检查模型、在 Blender 中微调，或批准进入 {next}。',
    pauseBannerReady: '阶段 {stage}：可在 Blender 中打开编辑、拉回修改，或进入下一阶段。',
    openInBlender: '在 Blender 中打开',
    openingBlender: '打开中...',
    pullFromBlender: '从 Blender 拉回',
    pullingBlender: '拉取中...',
    copyForAi: '复制给 AI',
    liveLogsTitle: '实时执行日志',
    idleStatus: '空闲',
    readyToWork: '准备就绪。',
    toastLess: '收起',
    toastClear: '清除',
    statusPending: '等待',
    statusQueued: '队列中',
    statusRunning: '运行中',
    statusWaiting: '待审批',
    statusDone: '完成',
    statusError: '错误',
    statusSkipped: '跳过',
    statusCancelled: '已取消',
    motionsTitle: '动作与动画 (阶段 08)',
    motionsCountOne: '1 个动作',
    motionsCountMany: '{n} 个动作',
    addMotion: '添加动作',
    presetCivilian: '平民 / NPC (5)',
    presetRts: 'RTS 套装 (5)',
    presetCombat: '战斗 (5)',
    generateMotions: '生成动作 (08)',
    motionNamePlaceholder: '例如 walk',
    motionPromptPlaceholder: '用英文描述动作，例如 A character walks forward calmly...',
    motionLoopTitle: '自动循环（阶段 09 无缝循环混合）',
    motionOneShotTitle: '单次播放动画',
    duplicateMotion: '复制动作',
    deleteMotion: '删除动作',
    mcpTitle: '连接任意 AI 代理 (MCP 服务器)',
    mcpDesc: 'Claude Code、Cursor、Antigravity、Windsurf 或 Codex 可与当前 Studio 窗口及本地 GPU 实时协同工作。',
    mcpHttpTitle: '1. Streamable HTTP',
    mcpHttpApps: 'Claude Code, Cursor, Antigravity, Windsurf, VS Code',
    mcpStdioTitle: '2. Stdio (自动启动)',
    mcpStdioApps: 'Claude Desktop, Cursor, Antigravity, Codex CLI',
    mcpCopied: '已复制',
    mcpCopyJson: '复制 JSON',
    mcpToolsHeading: '可用 MCP 工具',
    mcpDone: '完成',
    mcpCopiedToast: '已复制 MCP 配置',
  },
  pl: {
    appTitle: 'Avatar-Anything - 3D Character Pipeline Studio',
    appSubtitle: 'Liquid Glass WebGL2 · 10-etapowy lokalny flow AI · Qwen + Direct3D-V3 + UltraTex + SkinTokens + Blender + MCP',
    readiness: 'Gotowość',
    startDualGpu: 'Start GPU',
    startingDualGpuTitle: 'Uruchamianie workerów GPU',
    startingDualGpuDesc: 'Startuje ComfyUI GPU0 (:8189) i GPU1 (:8190)...',
    startingBlenderTitle: 'Uruchamianie Blendera 4.2',
    themeDark: 'Dark',
    themeLight: 'Light',
    languageLabel: 'Język interfejsu',
    queuePausedBadge: 'KOLEJKA WSTRZYMANA',
    queueAutoBadge: 'KOLEJKA AUTO (1 PO 1)',
    queueRemaining: 'Pozostało w kolejce:',
    queueNextUnit: 'Następna jednostka:',
    queueResume: 'Wznów kolejkę',
    queuePauseAfter: 'Wstrzymaj po bieżącej',
    queueClear: 'Wyczyść kolejkę',
    queueResumedToast: 'Wznowiono kolejkę automatyczną',
    queuePausedToast: 'Wstrzymano kolejkę',
    queuePausedDesc: 'Bieżąca jednostka dokończy się i kolejka zatrzyma się.',
    queueClearedToast: 'Wyczyszczono oczekujące zadania z kolejki',
    close: 'Zamknij',
    promptLabel: 'Opis postaci (prompt)',
    promptPlaceholder: 'np. medieval Polish winged hussar officer in leather brigandine and steel gorget, stylized realistic proportions, empty hands',
    charNameLabel: 'Nazwa postaci',
    randomSeedLabel: 'Losuj seed',
    poseLabel: 'Poza startowa (01-02)',
    d3dLabel: 'Direct3D-V3 (etap 04)',
    d3dFast: '1024 Szybki',
    d3dHero: '1536 Hero',
    retopoLabel: 'Silnik retopologii (05b)',
    verticesLabel: 'Wierzchołki',
    startPipeline: 'Uruchom pipeline',
    startingPipeline: 'Startuje...',
    modeStep: 'Krok po kroku',
    modeAuto: 'Full-Auto',
    stopGpu: 'Zatrzymaj',
    stopSentToast: 'Wysłano żądanie zatrzymania',
    projectsTitle: 'Projekty',
    refreshProjects: 'Odśwież listę projektów',
    newProjectBtn: 'Nowy projekt (T-pose)',
    noProjects: 'Brak projektów. Kliknij "Nowy projekt" lub "Uruchom pipeline".',
    cloneToTpose: 'Klonuj -> T-pose',
    poseAnimal: 'Zwierzę',
    stagesTitle: 'Etapy pipeline',
    selectAll: 'Wszystkie',
    clearAll: 'Wyczyść',
    checking: 'Sprawdzam...',
    stagePrefix: 'Etap',
    livePreview: 'Podgląd na żywo',
    compareTitle: 'Porównanie Split-Screen A / B',
    compareOpen: 'Porównaj A/B',
    compareClose: 'Zamknij A/B',
    rerun: 'Powtórz',
    newSeed: 'Nowy seed',
    fromThisStage: 'Od tego etapu',
    approveNext: 'Zatwierdź i dalej',
    approving: 'Dalej...',
    finishAuto: 'Dokończ auto',
    download: 'Pobierz',
    pauseBannerWait: 'Pauza po etapie {stage}: sprawdź wynik, popraw w Blenderze lub zatwierdź, aby przejść do {next}.',
    pauseBannerReady: 'Etap {stage}: otwórz model w Blenderze, pobierz poprawkę lub przejdź do kolejnego etapu.',
    openInBlender: 'Otwórz w Blenderze',
    openingBlender: 'Otwieram...',
    pullFromBlender: 'Pobierz z Blendera',
    pullingBlender: 'Pobieram...',
    copyForAi: 'Kopiuj dla AI',
    liveLogsTitle: 'Logi wykonania na żywo',
    idleStatus: 'Bezczynny',
    readyToWork: 'Gotowy do pracy.',
    toastLess: 'Zwiń',
    toastClear: 'Wyczyść',
    statusPending: 'czeka',
    statusQueued: 'kolejka',
    statusRunning: 'w trakcie',
    statusWaiting: 'zatwierdź',
    statusDone: 'gotowy',
    statusError: 'błąd',
    statusSkipped: 'pominięty',
    statusCancelled: 'przerwano',
    motionsTitle: 'Ruchy i animacje (etap 08)',
    motionsCountOne: '1 ruch',
    motionsCountMany: '{n} ruchów',
    addMotion: 'Dodaj ruch',
    presetCivilian: 'Cywil / NPC (5)',
    presetRts: 'Pakiet RTS (5)',
    presetCombat: 'Walka (5)',
    generateMotions: 'Generuj ruchy (08)',
    motionNamePlaceholder: 'np. walk',
    motionPromptPlaceholder: 'Opisz ruch po angielsku, np. A character walks forward calmly...',
    motionLoopTitle: 'Auto-pętla (płynne zapętlenie w etapie 09)',
    motionOneShotTitle: 'Jednorazowa animacja (one-shot)',
    duplicateMotion: 'Duplikuj ruch',
    deleteMotion: 'Usuń ruch',
    mcpTitle: 'Współpraca z dowolnym AI (MCP Server)',
    mcpDesc: 'Antigravity, Claude Code, Cursor, Windsurf lub Codex współdzieli to samo okno, projekty i karty GPU na żywo.',
    mcpHttpTitle: '1. Streamable HTTP',
    mcpHttpApps: 'Antigravity, Cursor, Windsurf, Claude Code, VS Code',
    mcpStdioTitle: '2. Stdio (auto-start)',
    mcpStdioApps: 'Claude Desktop, Cursor, Antigravity, Codex CLI',
    mcpCopied: 'Skopiowano',
    mcpCopyJson: 'Kopiuj JSON',
    mcpToolsHeading: 'Dostępne narzędzia MCP',
    mcpDone: 'Gotowe',
    mcpCopiedToast: 'Skopiowano konfigurację MCP',
  },
  de: {
    appTitle: 'Avatar-Anything - 3D Character Pipeline Studio',
    appSubtitle: 'Liquid Glass WebGL2 · 10-Stufen-KI-Flow · Qwen + Direct3D-V3 + UltraTex + SkinTokens + Blender + MCP',
    readiness: 'Bereitschaft',
    startDualGpu: 'GPU starten',
    startingDualGpuTitle: 'GPU-Worker werden gestartet',
    startingDualGpuDesc: 'Starte ComfyUI GPU0 (:8189) und GPU1 (:8190)...',
    startingBlenderTitle: 'Starte Blender 4.2',
    themeDark: 'Dunkel',
    themeLight: 'Hell',
    languageLabel: 'Sprache',
    queuePausedBadge: 'WARTESCHLANGE PAUSIERT',
    queueAutoBadge: 'AUTO-WARTESCHLANGE',
    queueRemaining: 'Offene Jobs:',
    queueNextUnit: 'Nächster Charakter:',
    queueResume: 'Fortsetzen',
    queuePauseAfter: 'Nach aktuellem pausieren',
    queueClear: 'Leeren',
    queueResumedToast: 'Warteschlange fortgesetzt',
    queuePausedToast: 'Warteschlange pausiert',
    queuePausedDesc: 'Der aktuelle Charakter wird noch abgeschlossen.',
    queueClearedToast: 'Wartende Jobs entfernt',
    close: 'Schließen',
    promptLabel: 'Charakterbeschreibung (Prompt)',
    promptPlaceholder: 'z. B. mittelalterlicher Ritter in polierter Stahlrüstung, realistische Spielproportionen, leere Hände',
    charNameLabel: 'Charaktername',
    randomSeedLabel: 'Zufälliger Seed',
    poseLabel: 'Startpose (01-02)',
    d3dLabel: 'Direct3D-V3 (Stufe 04)',
    d3dFast: '1024 Schnell',
    d3dHero: '1536 Hero',
    retopoLabel: 'Retopo-Engine (05b)',
    verticesLabel: 'Vertices',
    startPipeline: 'Pipeline starten',
    startingPipeline: 'Startet...',
    modeStep: 'Schrittweise',
    modeAuto: 'Vollautomatisch',
    stopGpu: 'Stoppen',
    stopSentToast: 'Stopp-Anfrage gesendet',
    projectsTitle: 'Projekte',
    refreshProjects: 'Projekte aktualisieren',
    newProjectBtn: 'Neues Projekt (T-Pose)',
    noProjects: 'Noch keine Projekte. Klicke auf "Neues Projekt" oder "Pipeline starten".',
    cloneToTpose: 'Klonen -> T-Pose',
    poseAnimal: 'Kreatur',
    stagesTitle: 'Pipeline-Stufen',
    selectAll: 'Alle',
    clearAll: 'Keine',
    checking: 'Prüfe...',
    stagePrefix: 'Stufe',
    livePreview: 'Live-Vorschau',
    compareTitle: 'Split-Screen A / B Vergleich',
    compareOpen: 'Vergleich A/B',
    compareClose: 'A/B schließen',
    rerun: 'Wiederholen',
    newSeed: 'Neuer Seed',
    fromThisStage: 'Ab dieser Stufe',
    approveNext: 'Freigeben & weiter',
    approving: 'Weiter...',
    finishAuto: 'Auto beenden',
    download: 'Herunterladen',
    pauseBannerWait: 'Pause nach {stage}: Ergebnis prüfen, in Blender bearbeiten oder für {next} freigeben.',
    pauseBannerReady: 'Stufe {stage}: Modell in Blender öffnen, Änderungen zurückholen oder fortfahren.',
    openInBlender: 'In Blender öffnen',
    openingBlender: 'Öffne...',
    pullFromBlender: 'Aus Blender holen',
    pullingBlender: 'Lade...',
    copyForAi: 'Für KI kopieren',
    liveLogsTitle: 'Live-Ausführungsprotokoll',
    idleStatus: 'Leerlauf',
    readyToWork: 'Bereit.',
    toastLess: 'Einklappen',
    toastClear: 'Leeren',
    statusPending: 'wartet',
    statusQueued: 'Warteschlange',
    statusRunning: 'läuft',
    statusWaiting: 'freigeben',
    statusDone: 'fertig',
    statusError: 'Fehler',
    statusSkipped: 'übersprungen',
    statusCancelled: 'abgebrochen',
    motionsTitle: 'Bewegungen & Animationen (Stufe 08)',
    motionsCountOne: '1 Bewegung',
    motionsCountMany: '{n} Bewegungen',
    addMotion: 'Hinzufügen',
    presetCivilian: 'Zivilist / NPC (5)',
    presetRts: 'RTS-Paket (5)',
    presetCombat: 'Kampf (5)',
    generateMotions: 'Animationen erzeugen (08)',
    motionNamePlaceholder: 'z. B. walk',
    motionPromptPlaceholder: 'Bewegung auf Englisch beschreiben, z. B. A character walks forward calmly...',
    motionLoopTitle: 'Auto-Loop (nahtlose Schleife in Stufe 09)',
    motionOneShotTitle: 'Einmalige Animation',
    duplicateMotion: 'Duplizieren',
    deleteMotion: 'Entfernen',
    mcpTitle: 'Mit jedem KI-Agenten verbinden (MCP Server)',
    mcpDesc: 'Claude Code, Cursor, Antigravity, Windsurf oder Codex teilen sich dieses Studio-Fenster und die lokalen GPUs live.',
    mcpHttpTitle: '1. Streamable HTTP',
    mcpHttpApps: 'Claude Code, Cursor, Antigravity, Windsurf, VS Code',
    mcpStdioTitle: '2. Stdio (Auto-Start)',
    mcpStdioApps: 'Claude Desktop, Cursor, Antigravity, Codex CLI',
    mcpCopied: 'Kopiert',
    mcpCopyJson: 'JSON kopieren',
    mcpToolsHeading: 'Verfügbare MCP-Tools',
    mcpDone: 'Fertig',
    mcpCopiedToast: 'MCP-Konfiguration kopiert',
  },
  fr: {
    appTitle: 'Avatar-Anything - 3D Character Pipeline Studio',
    appSubtitle: 'Liquid Glass WebGL2 · Flux IA local en 10 étapes · Qwen + Direct3D-V3 + UltraTex + SkinTokens + Blender + MCP',
    readiness: 'État',
    startDualGpu: 'Démarrer GPU',
    startingDualGpuTitle: 'Démarrage des workers GPU',
    startingDualGpuDesc: 'Lancement de ComfyUI GPU0 (:8189) et GPU1 (:8190)...',
    startingBlenderTitle: 'Lancement de Blender 4.2',
    themeDark: 'Sombre',
    themeLight: 'Clair',
    languageLabel: 'Langue',
    queuePausedBadge: 'FILE EN PAUSE',
    queueAutoBadge: 'FILE AUTO (1 PAR 1)',
    queueRemaining: 'En attente :',
    queueNextUnit: 'Personnage suivant :',
    queueResume: 'Reprendre',
    queuePauseAfter: 'Pause après actuel',
    queueClear: 'Vider la file',
    queueResumedToast: 'File automatique reprise',
    queuePausedToast: 'File mise en pause',
    queuePausedDesc: 'Le personnage en cours se terminera avant la pause.',
    queueClearedToast: 'File en attente vidée',
    close: 'Fermer',
    promptLabel: 'Description du personnage (prompt)',
    promptPlaceholder: 'ex. chevalier en armure d’acier poli avec écharpe cramoisie, proportions réalistes pour jeu vidéo, mains vides',
    charNameLabel: 'Nom du personnage',
    randomSeedLabel: 'Seed aléatoire',
    poseLabel: 'Pose initiale (01-02)',
    d3dLabel: 'Direct3D-V3 (étape 04)',
    d3dFast: '1024 Rapide',
    d3dHero: '1536 Héro',
    retopoLabel: 'Moteur retopo (05b)',
    verticesLabel: 'Sommets',
    startPipeline: 'Lancer le pipeline',
    startingPipeline: 'Démarrage...',
    modeStep: 'Étape par étape',
    modeAuto: 'Full-Auto',
    stopGpu: 'Arrêter',
    stopSentToast: 'Demande d’arrêt envoyée',
    projectsTitle: 'Projets',
    refreshProjects: 'Actualiser la liste',
    newProjectBtn: 'Nouveau projet (T-pose)',
    noProjects: 'Aucun projet. Cliquez sur « Nouveau projet » ou « Lancer le pipeline ».',
    cloneToTpose: 'Cloner -> T-pose',
    poseAnimal: 'Créature',
    stagesTitle: 'Étapes du pipeline',
    selectAll: 'Tout',
    clearAll: 'Effacer',
    checking: 'Vérification...',
    stagePrefix: 'Étape',
    livePreview: 'Aperçu en direct',
    compareTitle: 'Comparaison écran partagé A / B',
    compareOpen: 'Comparer A/B',
    compareClose: 'Fermer A/B',
    rerun: 'Relancer',
    newSeed: 'Nouveau seed',
    fromThisStage: 'Depuis cette étape',
    approveNext: 'Valider et continuer',
    approving: 'Suite...',
    finishAuto: 'Terminer auto',
    download: 'Télécharger',
    pauseBannerWait: 'Pause après {stage} : inspectez le rendu, modifiez dans Blender ou validez pour {next}.',
    pauseBannerReady: 'Étape {stage} : ouvrez le modèle dans Blender, récupérez vos retouches ou passez à la suite.',
    openInBlender: 'Ouvrir dans Blender',
    openingBlender: 'Ouverture...',
    pullFromBlender: 'Importer de Blender',
    pullingBlender: 'Import...',
    copyForAi: 'Copier pour IA',
    liveLogsTitle: 'Journaux d’exécution en direct',
    idleStatus: 'Inactif',
    readyToWork: 'Prêt.',
    toastLess: 'Réduire',
    toastClear: 'Effacer',
    statusPending: 'en attente',
    statusQueued: 'file',
    statusRunning: 'en cours',
    statusWaiting: 'valider',
    statusDone: 'terminé',
    statusError: 'erreur',
    statusSkipped: 'ignoré',
    statusCancelled: 'annulé',
    motionsTitle: 'Mouvements et animations (étape 08)',
    motionsCountOne: '1 mouvement',
    motionsCountMany: '{n} mouvements',
    addMotion: 'Ajouter',
    presetCivilian: 'Civil / PNJ (5)',
    presetRts: 'Pack RTS (5)',
    presetCombat: 'Combat (5)',
    generateMotions: 'Générer mouvements (08)',
    motionNamePlaceholder: 'ex. walk',
    motionPromptPlaceholder: 'Décrivez le mouvement en anglais, ex. A character walks forward calmly...',
    motionLoopTitle: 'Boucle auto (fusion cyclique à l’étape 09)',
    motionOneShotTitle: 'Animation unique',
    duplicateMotion: 'Dupliquer',
    deleteMotion: 'Supprimer',
    mcpTitle: 'Connecter n’importe quel agent IA (MCP)',
    mcpDesc: 'Claude Code, Cursor, Antigravity, Windsurf ou Codex partagent cette fenêtre Studio et vos GPU en direct.',
    mcpHttpTitle: '1. Streamable HTTP',
    mcpHttpApps: 'Claude Code, Cursor, Antigravity, Windsurf, VS Code',
    mcpStdioTitle: '2. Stdio (démarrage auto)',
    mcpStdioApps: 'Claude Desktop, Cursor, Antigravity, Codex CLI',
    mcpCopied: 'Copié',
    mcpCopyJson: 'Copier JSON',
    mcpToolsHeading: 'Outils MCP disponibles',
    mcpDone: 'Terminé',
    mcpCopiedToast: 'Configuration MCP copiée',
  },
  pt: {
    appTitle: 'Avatar-Anything - 3D Character Pipeline Studio',
    appSubtitle: 'Liquid Glass WebGL2 · Fluxo local de IA em 10 etapas · Qwen + Direct3D-V3 + UltraTex + SkinTokens + Blender + MCP',
    readiness: 'Prontidão',
    startDualGpu: 'Iniciar GPU',
    startingDualGpuTitle: 'Iniciando workers GPU',
    startingDualGpuDesc: 'Iniciando ComfyUI GPU0 (:8189) e GPU1 (:8190)...',
    startingBlenderTitle: 'Abrindo Blender 4.2',
    themeDark: 'Escuro',
    themeLight: 'Claro',
    languageLabel: 'Idioma',
    queuePausedBadge: 'FILA PAUSADA',
    queueAutoBadge: 'FILA AUTO (1 POR VEZ)',
    queueRemaining: 'Restantes na fila:',
    queueNextUnit: 'Próximo personagem:',
    queueResume: 'Retomar fila',
    queuePauseAfter: 'Pausar após atual',
    queueClear: 'Limpar fila',
    queueResumedToast: 'Fila automática retomada',
    queuePausedToast: 'Fila pausada',
    queuePausedDesc: 'O personagem atual será concluído antes de pausar.',
    queueClearedToast: 'Tarefas pendentes removidas da fila',
    close: 'Fechar',
    promptLabel: 'Descrição do personagem (prompt)',
    promptPlaceholder: 'ex. cavaleiro medieval com armadura de aço polido e faixa carmesim, proporções realistas de jogo, mãos vazias',
    charNameLabel: 'Nome do personagem',
    randomSeedLabel: 'Seed aleatória',
    poseLabel: 'Pose inicial (01-02)',
    d3dLabel: 'Direct3D-V3 (etapa 04)',
    d3dFast: '1024 Rápido',
    d3dHero: '1536 Hero',
    retopoLabel: 'Motor retopo (05b)',
    verticesLabel: 'Vértices',
    startPipeline: 'Iniciar pipeline',
    startingPipeline: 'Iniciando...',
    modeStep: 'Passo a passo',
    modeAuto: 'Full-Auto',
    stopGpu: 'Parar',
    stopSentToast: 'Solicitação de parada enviada',
    projectsTitle: 'Projetos',
    refreshProjects: 'Atualizar projetos',
    newProjectBtn: 'Novo projeto (T-pose)',
    noProjects: 'Sem projetos. Clique em "Novo projeto" ou "Iniciar pipeline".',
    cloneToTpose: 'Clonar -> T-pose',
    poseAnimal: 'Criatura',
    stagesTitle: 'Etapas do pipeline',
    selectAll: 'Todas',
    clearAll: 'Limpar',
    checking: 'Verificando...',
    stagePrefix: 'Etapa',
    livePreview: 'Visualização ao vivo',
    compareTitle: 'Comparação Split-Screen A / B',
    compareOpen: 'Comparar A/B',
    compareClose: 'Fechar A/B',
    rerun: 'Refazer',
    newSeed: 'Nova seed',
    fromThisStage: 'A partir daqui',
    approveNext: 'Aprovar e avançar',
    approving: 'Avançando...',
    finishAuto: 'Concluir auto',
    download: 'Baixar',
    pauseBannerWait: 'Pausa após {stage}: revise o resultado, edite no Blender ou aprove para seguir para {next}.',
    pauseBannerReady: 'Etapa {stage}: abra o modelo no Blender, traga ajustes de volta ou avance.',
    openInBlender: 'Abrir no Blender',
    openingBlender: 'Abrindo...',
    pullFromBlender: 'Trazer do Blender',
    pullingBlender: 'Importando...',
    copyForAi: 'Copiar para IA',
    liveLogsTitle: 'Logs de execução ao vivo',
    idleStatus: 'Inativo',
    readyToWork: 'Pronto para gerar.',
    toastLess: 'Recolher',
    toastClear: 'Limpar',
    statusPending: 'aguardando',
    statusQueued: 'fila',
    statusRunning: 'executando',
    statusWaiting: 'aprovar',
    statusDone: 'pronto',
    statusError: 'erro',
    statusSkipped: 'ignorado',
    statusCancelled: 'cancelado',
    motionsTitle: 'Movimentos e animações (etapa 08)',
    motionsCountOne: '1 movimento',
    motionsCountMany: '{n} movimentos',
    addMotion: 'Adicionar',
    presetCivilian: 'Civil / NPC (5)',
    presetRts: 'Pacote RTS (5)',
    presetCombat: 'Combate (5)',
    generateMotions: 'Gerar movimentos (08)',
    motionNamePlaceholder: 'ex. walk',
    motionPromptPlaceholder: 'Descreva o movimento em inglês, ex. A character walks forward calmly...',
    motionLoopTitle: 'Auto-loop (ciclo contínuo na etapa 09)',
    motionOneShotTitle: 'Animação única',
    duplicateMotion: 'Duplicar',
    deleteMotion: 'Remover',
    mcpTitle: 'Conectar qualquer agente de IA (MCP)',
    mcpDesc: 'Claude Code, Cursor, Antigravity, Windsurf ou Codex compartilham esta janela do Studio e suas GPUs ao vivo.',
    mcpHttpTitle: '1. Streamable HTTP',
    mcpHttpApps: 'Claude Code, Cursor, Antigravity, Windsurf, VS Code',
    mcpStdioTitle: '2. Stdio (auto-início)',
    mcpStdioApps: 'Claude Desktop, Cursor, Antigravity, Codex CLI',
    mcpCopied: 'Copiado',
    mcpCopyJson: 'Copiar JSON',
    mcpToolsHeading: 'Ferramentas MCP disponíveis',
    mcpDone: 'Concluído',
    mcpCopiedToast: 'Configuração MCP copiada',
  },
  hi: {
    appTitle: 'Avatar-Anything - 3D Character Pipeline Studio',
    appSubtitle: 'Liquid Glass WebGL2 · 10-स्टेज लोकल AI फ्लो · Qwen + Direct3D-V3 + UltraTex + SkinTokens + Blender + MCP',
    readiness: 'तैयारी',
    startDualGpu: 'GPU शुरू करें',
    startingDualGpuTitle: 'GPU वर्कर शुरू हो रहे हैं',
    startingDualGpuDesc: 'ComfyUI GPU0 (:8189) और GPU1 (:8190) शुरू हो रहे हैं...',
    startingBlenderTitle: 'Blender 4.2 शुरू हो रहा है',
    themeDark: 'डार्क',
    themeLight: 'लाइट',
    languageLabel: 'भाषा',
    queuePausedBadge: 'क्यू रुकी हुई है',
    queueAutoBadge: 'ऑटो क्यू (एक-एक करके)',
    queueRemaining: 'बाकी कार्य:',
    queueNextUnit: 'अगला कैरेक्टर:',
    queueResume: 'क्यू जारी रखें',
    queuePauseAfter: 'वर्तमान के बाद रोकें',
    queueClear: 'क्यू साफ करें',
    queueResumedToast: 'ऑटो क्यू फिर से शुरू हुई',
    queuePausedToast: 'क्यू रोकी गई',
    queuePausedDesc: 'वर्तमान कैरेक्टर पूरा होने के बाद रुकेगी।',
    queueClearedToast: 'पेंडिंग कार्य हटा दिए गए',
    close: 'बंद करें',
    promptLabel: 'कैरेक्टर विवरण (Prompt)',
    promptPlaceholder: 'उदा. पॉलिश स्टील कवच और लाल कमरबंद वाला मध्यकालीन योद्धा, गेम-रेडी अनुपात, खाली हाथ',
    charNameLabel: 'कैरेक्टर का नाम',
    randomSeedLabel: 'रैंडम सीड',
    poseLabel: 'प्रारंभिक पोज़ (01-02)',
    d3dLabel: 'Direct3D-V3 (स्टेज 04)',
    d3dFast: '1024 तेज़',
    d3dHero: '1536 हीरो',
    retopoLabel: 'रेटोपो इंजन (05b)',
    verticesLabel: 'वर्टिसेस',
    startPipeline: 'पाइपलाइन चलाएं',
    startingPipeline: 'शुरू हो रहा है...',
    modeStep: 'स्टेप-बाय-स्टेप',
    modeAuto: 'फुल-ऑटो',
    stopGpu: 'रोकें',
    stopSentToast: 'रोकने का अनुरोध भेजा गया',
    projectsTitle: 'प्रोजेक्ट्स',
    refreshProjects: 'सूची रीफ्रेश करें',
    newProjectBtn: 'नया प्रोजेक्ट (T-pose)',
    noProjects: 'कोई प्रोजेक्ट नहीं। "नया प्रोजेक्ट" या "पाइपलाइन चलाएं" पर क्लिक करें।',
    cloneToTpose: 'क्लोन -> T-pose',
    poseAnimal: 'जीव',
    stagesTitle: 'पाइपलाइन चरण',
    selectAll: 'सभी',
    clearAll: 'साफ करें',
    checking: 'जांच हो रही है...',
    stagePrefix: 'चरण',
    livePreview: 'लाइव प्रीव्यू',
    compareTitle: 'स्प्लिट-स्क्रीन A / B तुलना',
    compareOpen: 'तुलना A/B',
    compareClose: 'A/B बंद करें',
    rerun: 'दोबारा चलाएं',
    newSeed: 'नया सीड',
    fromThisStage: 'इस चरण से',
    approveNext: 'स्वीकृत करें और आगे बढ़ें',
    approving: 'जारी है...',
    finishAuto: 'ऑटो पूरा करें',
    download: 'डाउनलोड',
    pauseBannerWait: 'चरण {stage} के बाद रुका: परिणाम जांचें, Blender में सुधारें या {next} के लिए स्वीकृत करें।',
    pauseBannerReady: 'चरण {stage}: मॉडल Blender में खोलें, बदलाव वापस लाएं या अगले चरण पर जाएं।',
    openInBlender: 'Blender में खोलें',
    openingBlender: 'खुल रहा है...',
    pullFromBlender: 'Blender से वापस लाएं',
    pullingBlender: 'लाया जा रहा है...',
    copyForAi: 'AI के लिए कॉपी करें',
    liveLogsTitle: 'लाइव निष्पादन लॉग',
    idleStatus: 'निष्क्रिय',
    readyToWork: 'काम के लिए तैयार।',
    toastLess: 'समेटें',
    toastClear: 'साफ करें',
    statusPending: 'प्रतीक्षा',
    statusQueued: 'क्यू में',
    statusRunning: 'चल रहा है',
    statusWaiting: 'स्वीकृत करें',
    statusDone: 'पूरा हुआ',
    statusError: 'त्रुटि',
    statusSkipped: 'छोड़ा गया',
    statusCancelled: 'रद्द',
    motionsTitle: 'मोशन और एनिमेशन (स्टेज 08)',
    motionsCountOne: '1 मोशन',
    motionsCountMany: '{n} मोशन',
    addMotion: 'मोशन जोड़ें',
    presetCivilian: 'नागरिक / NPC (5)',
    presetRts: 'RTS पैक (5)',
    presetCombat: 'युद्ध (5)',
    generateMotions: 'मोशन बनाएं (08)',
    motionNamePlaceholder: 'उदा. walk',
    motionPromptPlaceholder: 'अंग्रेजी में मोशन लिखें, उदा. A character walks forward calmly...',
    motionLoopTitle: 'ऑटो-लूप (स्टेज 09 में सहज लूप)',
    motionOneShotTitle: 'एक बार का एनिमेशन',
    duplicateMotion: 'डुप्लिकेट करें',
    deleteMotion: 'हटाएं',
    mcpTitle: 'किसी भी AI एजेंट से जुड़ें (MCP सर्वर)',
    mcpDesc: 'Claude Code, Cursor, Antigravity, Windsurf या Codex इस लाइव विंडो और लोकल GPU को साझा करते हैं।',
    mcpHttpTitle: '1. Streamable HTTP',
    mcpHttpApps: 'Claude Code, Cursor, Antigravity, Windsurf, VS Code',
    mcpStdioTitle: '2. Stdio (ऑटो-स्टार्ट)',
    mcpStdioApps: 'Claude Desktop, Cursor, Antigravity, Codex CLI',
    mcpCopied: 'कॉपी किया गया',
    mcpCopyJson: 'JSON कॉपी करें',
    mcpToolsHeading: 'उपलब्ध MCP टूल्स',
    mcpDone: 'पूर्ण',
    mcpCopiedToast: 'MCP कॉन्फ़िग कॉपी की गई',
  },
}

interface I18nContextValue {
  lang: LangCode
  setLang: (code: LangCode) => void
  t: TranslationDict
  fmt: (template: string, vars: Record<string, string | number>) => string
}

const I18nContext = createContext<I18nContextValue>({
  lang: 'en',
  setLang: () => {},
  t: TRANSLATIONS.en,
  fmt: (s) => s,
})

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<LangCode>(() => detectSystemLanguage())

  const setLang = (code: LangCode) => {
    setLangState(code)
    try {
      localStorage.setItem(STORAGE_KEY, code)
    } catch {
      // ignore storage errors
    }
  }

  useEffect(() => {
    document.documentElement.lang = lang === 'zh' ? 'zh-CN' : lang
  }, [lang])

  const value = useMemo<I18nContextValue>(
    () => ({
      lang,
      setLang,
      t: TRANSLATIONS[lang] || TRANSLATIONS.en,
      fmt: (template, vars) =>
        template.replace(/\{(\w+)\}/g, (_, k) => (vars[k] !== undefined ? String(vars[k]) : `{${k}}`)),
    }),
    [lang],
  )

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

export function useI18n() {
  return useContext(I18nContext)
}
