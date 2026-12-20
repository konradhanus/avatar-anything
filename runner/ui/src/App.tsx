import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Box,
  Check,
  Columns2,
  Copy,
  Cpu,
  Dices,
  Download,
  FastForward,
  FileBox,
  FolderPlus,
  Globe,
  Layers,
  ListOrdered,
  Loader2,
  Moon,
  Pause,
  Play,
  RefreshCw,
  RotateCw,
  Send,
  Sparkles,
  Square,
  Sun,
  Terminal,
  Upload,
  Wand2,
  X,
  Zap,
} from 'lucide-react'
import {
  GlassButton,
  GlassButtonGroup,
  GlassButtonGroupItem,
  GlassButtonGroupSeparator,
  GlassCard,
  GlassStyles,
  GlassTabs,
  setGlassTempo,
} from './components/liquid-glass'
import type { GlassOptics } from './components/liquid-glass/glass-layer'
import { GlassInput } from './components/liquid-glass/glass-input'
import { GlassToaster, toast } from './components/liquid-glass/glass-toast'
import { Checkbox } from './components/liquid-glass/controls/Checkbox'
import { RangeSlider } from './components/liquid-glass/controls/RangeSlider'
import { api } from './api'
import { SUPPORTED_LANGUAGES, useI18n, type LangCode } from './i18n/translations'
import { Viewport3D } from './components/Viewport3D'
import { McpDialog } from './components/McpDialog'
import { MotionsEditor } from './components/MotionsEditor'
import {
  DEFAULT_STAGES_META,
  type Artifact,
  type D3dQuality,
  type MotionItem,
  type NavItem,
  type PoseMode,
  type ReadinessItem,
  type RetopoMode,
  type RunMode,
  type RunState,
  type StageMeta,
  type StageProgressEvent,
  type StatusResponse,
  type ThemeMode,
} from './types'

setGlassTempo('quick')

// True physical Liquid Glass optics for Studio cards:
// Rounded optical bezel refraction + subtle chromatic dispersion + cursor-reactive rim sheen,
// with a clearer edge (`frostEdge: 0.35`) and balanced translucent frosted interior so text stays crisp.
const STUDIO_CARD_OPTICS: GlassOptics = {
  bendMode: 'bezel',
  bendDepth: 0.24,
  refraction: 1.5,
  dispersion: 0.55,
  rimShine: 0.65,
  light: 0.72,
  fresnel: 0.65,
  inner: 0.35,
  reflection: 0.52,
  caustic: 0.32,
  cursorLight: true,
  saturation: 1.65,
  frostMix: 0.88,
  frostEdge: 0.34,
  borderColor: '#ffffff',
  borderAlpha: 0.72,
  borderWidth: 1.0,
  outlineColor: '#0f172a',
  outlineAlpha: 0.12,
  outlineWidth: 0.75,
  shadow: 0,
  dark: {
    tintColor: '#121826',
    tint: 0.44,
    borderColor: '#ffffff',
    borderAlpha: 0.24,
    outlineColor: '#000000',
    outlineAlpha: 0.35,
  },
}

function formatRunDate(ts?: number) {
  if (!ts) return ''
  try {
    const d = new Date(ts * 1000)
    const pad = (n: number) => String(n).padStart(2, '0')
    return `${pad(d.getDate())}.${pad(d.getMonth() + 1)} ${pad(d.getHours())}:${pad(d.getMinutes())}`
  } catch {
    return ''
  }
}

function badgeToneClass(status?: string) {
  switch (status) {
    case 'done':
      return 'lg-pill-ok'
    case 'running':
    case 'waiting_approval':
      return 'lg-pill-warn'
    case 'error':
      return 'lg-pill-err'
    default:
      return ''
  }
}

export default function App() {
  const { lang, setLang, t, fmt } = useI18n()

  const statusLabel = (s?: string) => {
    switch (s) {
      case 'pending': return t.statusPending
      case 'queued': return t.statusQueued
      case 'running': return t.statusRunning
      case 'waiting_approval': return t.statusWaiting
      case 'done': return t.statusDone
      case 'error': return t.statusError
      case 'skipped': return t.statusSkipped
      case 'cancelled': return t.statusCancelled
      default: return s || ''
    }
  }

  const [theme, setTheme] = useState<ThemeMode>(() => {
    try {
      const saved = localStorage.getItem('lg_studio_theme')
      return saved === 'light' ? 'light' : 'dark'
    } catch {
      return 'dark'
    }
  })

  // System telemetry
  const [statusData, setStatusData] = useState<StatusResponse | null>(null)
  const [stagesMeta, setStagesMeta] = useState<StageMeta[]>(DEFAULT_STAGES_META)
  const [readiness, setReadiness] = useState<Record<string, ReadinessItem>>({})
  const [selectedStages, setSelectedStages] = useState<Set<string>>(() => new Set(DEFAULT_STAGES_META.map((s) => s.id)))

  // Projects & active run
  const [runs, setRuns] = useState<RunState[]>([])
  const [currentRun, setCurrentRun] = useState<RunState | null>(null)
  const [draftMode, setDraftMode] = useState(false)
  const [draftHint, setDraftHint] = useState<string | null>(null)
  const [selectedStageId, setSelectedStageId] = useState<string | null>(null)
  const [selectedArtifactUrl, setSelectedArtifactUrl] = useState<string | null>(null)
  const [stageProgress, setStageProgress] = useState<Record<string, StageProgressEvent>>({})
  const [activeProgressText, setActiveProgressText] = useState('Bezczynny')

  // Composer inputs
  const [prompt, setPrompt] = useState('')
  const [charName, setCharName] = useState('')
  const [poseMode, setPoseMode] = useState<PoseMode>('t_pose')
  const [d3dQuality, setD3dQuality] = useState<D3dQuality>('1024')
  const [retopoMode, setRetopoMode] = useState<RetopoMode>('face_adaptive')
  const [vertNum, setVertNum] = useState<number>(10000)
  const [seed, setSeed] = useState<number>(42)
  const [runMode, setRunMode] = useState<RunMode>('step')
  const [animMotions, setAnimMotions] = useState<MotionItem[]>([
    { name: 'walk', prompt: 'A warrior walks forward calmly and stops in a ready stance.', duration: 3.0 },
  ])

  // Compare mode
  const [compareMode, setCompareMode] = useState(false)
  const [compareLeftUrl, setCompareLeftUrl] = useState<string | null>(null)
  const [compareRightUrl, setCompareRightUrl] = useState<string | null>(null)

  // Modals & collab
  const [mcpDialogOpen, setMcpDialogOpen] = useState(false)
  const [aiBannerMsg, setAiBannerMsg] = useState<string | null>(null)
  const [blenderBusy, setBlenderBusy] = useState<'send' | 'pull' | null>(null)
  const [startingRun, setStartingRun] = useState(false)
  const [approvingRun, setApprovingRun] = useState(false)

  const promptRef = useRef<HTMLTextAreaElement>(null)
  const logRef = useRef<HTMLPreElement>(null)
  const currentRunIdRef = useRef<string | null>(null)
  const draftModeRef = useRef<boolean>(false)
  const compareModeRef = useRef<boolean>(false)
  const stagesInitRef = useRef<boolean>(false)
  const autoOpenedRef = useRef<boolean>(false)

  currentRunIdRef.current = currentRun?.id || null
  draftModeRef.current = draftMode
  compareModeRef.current = compareMode

  // Sync theme to documentElement so Tailwind v4 + Liquid Glass WebGL2 engine switch together cleanly
  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle('dark', theme === 'dark')
    root.setAttribute('data-theme', theme)
    try {
      localStorage.setItem('lg_studio_theme', theme)
    } catch {}
    const id = requestAnimationFrame(() => {
      document.querySelectorAll('[data-glass-host]').forEach((el) => el.dispatchEvent(new Event('glass-measure')))
      window.dispatchEvent(new Event('resize'))
    })
    return () => cancelAnimationFrame(id)
  }, [theme])

  // Auto re-measure every Liquid Glass WebGL2 host whenever dynamic content changes card height!
  useEffect(() => {
    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        entry.target.dispatchEvent(new Event('glass-measure'))
      }
    })
    const observeAll = () => {
      document.querySelectorAll('[data-glass-host]').forEach((el) => ro.observe(el))
    }
    observeAll()
    const mo = new MutationObserver(() => observeAll())
    mo.observe(document.body, { childList: true, subtree: true })
    return () => {
      ro.disconnect()
      mo.disconnect()
    }
  }, [])

  // Auto-scroll logs when updated
  useEffect(() => {
    if (logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight
    }
  }, [currentRun?.logs?.length])

  const allNavItems: NavItem[] = useMemo(() => {
    if (!currentRun) return []
    const list: NavItem[] = []
    for (const meta of stagesMeta) {
      const arts = currentRun.stages?.[meta.id]?.artifacts || []
      for (const art of arts) {
        list.push({ stageId: meta.id, stageNum: meta.num, stageName: meta.name, art })
      }
    }
    return list
  }, [currentRun, stagesMeta])

  const stageArtifacts: Artifact[] = useMemo(() => {
    if (!currentRun || !selectedStageId) return []
    return currentRun.stages?.[selectedStageId]?.artifacts || []
  }, [currentRun, selectedStageId])

  // Explicit measure nudge after async data loads (runs, artifacts, compare, banner)
  useEffect(() => {
    const id = requestAnimationFrame(() => {
      document.querySelectorAll('[data-glass-host]').forEach((el) => el.dispatchEvent(new Event('glass-measure')))
    })
    return () => cancelAnimationFrame(id)
  }, [runs.length, stagesMeta.length, stageArtifacts.length, compareMode, aiBannerMsg, animMotions.length])

  const selectedArtifact: Artifact | null = useMemo(() => {
    if (!stageArtifacts.length) return null
    return stageArtifacts.find((a) => a.url === selectedArtifactUrl) || stageArtifacts[stageArtifacts.length - 1]
  }, [stageArtifacts, selectedArtifactUrl])

  const sanitizeMotions = useCallback((list: MotionItem[]): MotionItem[] => {
    const valid = list
      .map((m, i) => ({
        name: (m.name || '').trim() || `motion_${String(i + 1).padStart(2, '0')}`,
        prompt: (m.prompt || '').trim(),
        duration: Math.max(1.0, Math.min(10.0, Number(m.duration) || 3.0)),
      }))
      .filter((m) => m.prompt.length > 0)
    return valid.length ? valid : [{ name: 'walk', prompt: 'A game character walks forward calmly and stops.', duration: 3.0 }]
  }, [])

  const applyRunToForm = useCallback((r: RunState) => {
    setPrompt(r.prompt || '')
    setCharName(r.name || '')
    setPoseMode(r.pose_mode === 'a_pose_wide' ? 'a_pose_wide' : r.pose_mode === 'creature_neutral' ? 'creature_neutral' : 't_pose')
    setD3dQuality(r.d3d_quality === '1024' ? '1024' : '1536')
    setRetopoMode(r.retopo_mode === 'lato2' ? 'lato2' : 'face_adaptive')
    setVertNum(Number(r.vert_num) || 10000)
    setSeed(Number(r.seed) || 42)
    setRunMode(r.step_by_step === false ? 'auto' : 'step')
    if (Array.isArray(r.anim_motions) && r.anim_motions.length > 0) {
      setAnimMotions(
        r.anim_motions.map((m, i) => ({
          name: m.name || `motion_${String(i + 1).padStart(2, '0')}`,
          prompt: m.prompt || '',
          duration: Number(m.duration) || 3.0,
        })),
      )
    } else {
      setAnimMotions([
        {
          name: 'motion_01',
          prompt: r.anim_prompt || 'A game character walks forward calmly and stops.',
          duration: 3.0,
        },
      ])
    }
  }, [])

  const openRun = useCallback(
    async (runId: string, focusStageId?: string | null) => {
      try {
        const r = await api.getRun(runId)
        setCompareMode(false)
        setDraftMode(false)
        setDraftHint(null)
        setCurrentRun(r)
        applyRunToForm(r)
        const sid = focusStageId || r.latest_artifact?.stage_id || stagesMeta[0]?.id || '01_concept'
        setSelectedStageId(sid)
        const arts = r.stages?.[sid]?.artifacts || []
        setSelectedArtifactUrl(arts.length ? arts[arts.length - 1].url : null)
      } catch (err) {
        toast.error({ title: 'Nie mozna otworzyc projektu', description: String(err) })
      }
    },
    [applyRunToForm, stagesMeta],
  )

  const refreshStatus = useCallback(async () => {
    try {
      const d = await api.status()
      setStatusData(d)
      setReadiness(d.readiness || {})
      if (!stagesInitRef.current && Array.isArray(d.stages_meta) && d.stages_meta.length > 0) {
        stagesInitRef.current = true
        setStagesMeta(d.stages_meta)
        setSelectedStages(new Set(d.stages_meta.map((s) => s.id)))
      }
    } catch {
      setStatusData(null)
    }
  }, [])

  const refreshRuns = useCallback(
    async (autoOpen = false) => {
      try {
        const d = await api.listRuns()
        const list = d.runs || []
        setRuns(list)
        if (autoOpen && !autoOpenedRef.current && !currentRunIdRef.current && !draftModeRef.current && list.length > 0) {
          autoOpenedRef.current = true
          await openRun(list[0].id)
        }
      } catch {}
    },
    [openRun],
  )

  // Initial load + status polling
  useEffect(() => {
    refreshStatus()
    refreshRuns(true)
    const timer = setInterval(refreshStatus, 4000)
    return () => clearInterval(timer)
  }, [refreshStatus, refreshRuns])

  // SSE Live Stream
  useEffect(() => {
    let es: EventSource | null = null
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null
    let closed = false

    const connect = () => {
      if (closed) return
      es = new EventSource('/api/events')
      es.onmessage = (ev) => {
        let msg: { event: string; data: any }
        try {
          msg = JSON.parse(ev.data)
        } catch {
          return
        }
        const { event, data } = msg
        if (event === 'run_update' && data?.id) {
          setRuns((prev) => {
            const idx = prev.findIndex((r) => r.id === data.id)
            if (idx >= 0) {
              const copy = [...prev]
              copy[idx] = data
              return copy
            }
            return [data, ...prev]
          })
          if ((!currentRunIdRef.current && !draftModeRef.current) || currentRunIdRef.current === data.id) {
            setCurrentRun(data)
            if (document.activeElement !== promptRef.current && data.prompt) setPrompt(data.prompt)
            if (data.pose_mode) setPoseMode(data.pose_mode === 'a_pose_wide' ? 'a_pose_wide' : data.pose_mode === 'creature_neutral' ? 'creature_neutral' : 't_pose')
            if (data.d3d_quality) setD3dQuality(data.d3d_quality === '1024' ? '1024' : '1536')
            if (data.retopo_mode) setRetopoMode(data.retopo_mode === 'lato2' ? 'lato2' : 'face_adaptive')
            if (data.step_by_step !== undefined) setRunMode(data.step_by_step === false ? 'auto' : 'step')
          }
        } else if (event === 'log' && data?.run_id) {
          if (currentRunIdRef.current === data.run_id) {
            setCurrentRun((prev) => {
              if (!prev || prev.id !== data.run_id) return prev
              const nextLogs = [...(prev.logs || []), data.line].slice(-500)
              return { ...prev, logs: nextLogs }
            })
          }
        } else if (event === 'progress' && data?.stage_id) {
          setStageProgress((prev) => ({ ...prev, [data.stage_id]: data }))
          const gpuTag = data.gpu !== undefined ? `[GPU${data.gpu}] ` : ''
          setActiveProgressText(`${gpuTag}${data.stage_id}: ${data.value}/${data.max} (${data.percent}%)`)
        } else if (event === 'artifact' && data?.run_id) {
          if (currentRunIdRef.current === data.run_id && !compareModeRef.current) {
            setSelectedStageId(data.stage_id)
            setSelectedArtifactUrl(data.artifact?.url || null)
          }
        } else if (event === 'motion_preview_ready' && data?.run_id) {
          if (currentRunIdRef.current === data.run_id && data.clip_name) {
            setActiveProgressText(`Podglad postaci gotowy: ${data.clip_name}`)
          }
        } else if (event === 'queue_update' && data) {
          setStatusData((prev) => (prev ? { ...prev, batch_queue: data } : prev))
        } else if (event === 'ai_activity' && data) {
          const text = data.summary || `AI wykonalo: ${data.tool}`
          setAiBannerMsg(text)
          toast.info({ title: 'AI (MCP)', description: text })
        } else if (event === 'ui_focus' && data) {
          const note = data.note ? `${data.actor || 'AI'}: ${data.note}` : null
          if (note) {
            setAiBannerMsg(note)
            toast.info({ title: data.actor || 'AI (MCP)', description: data.note })
          }
          if (data.run_id && currentRunIdRef.current !== data.run_id) {
            openRun(data.run_id, data.stage_id)
          } else if (data.stage_id) {
            setSelectedStageId(data.stage_id)
          }
        }
      }
      es.onerror = () => {
        es?.close()
        if (!closed) reconnectTimer = setTimeout(connect, 2000)
      }
    }
    connect()

    return () => {
      closed = true
      if (reconnectTimer) clearTimeout(reconnectTimer)
      es?.close()
    }
  }, [openRun])

  const selectStage = useCallback(
    (stageId: string) => {
      setSelectedStageId(stageId)
      const arts = currentRun?.stages?.[stageId]?.artifacts || []
      setSelectedArtifactUrl(arts.length ? arts[arts.length - 1].url : null)
    },
    [currentRun],
  )

  const navigateGallery = useCallback(
    (delta: number) => {
      if (!allNavItems.length) return
      if (compareMode && allNavItems.length >= 2) {
        let rIdx = allNavItems.findIndex((it) => it.art.url === compareRightUrl)
        if (rIdx < 1) rIdx = allNavItems.length - 1
        const nextR = Math.max(1, Math.min(allNavItems.length - 1, rIdx + delta))
        setCompareLeftUrl(allNavItems[nextR - 1].art.url)
        setCompareRightUrl(allNavItems[nextR].art.url)
        return
      }
      let idx = allNavItems.findIndex((it) => it.art.url === selectedArtifact?.url)
      if (idx < 0) idx = allNavItems.length - 1
      const nextIdx = Math.max(0, Math.min(allNavItems.length - 1, idx + delta))
      const target = allNavItems[nextIdx]
      if (!target) return
      setSelectedStageId(target.stageId)
      setSelectedArtifactUrl(target.art.url)
    },
    [allNavItems, compareMode, compareRightUrl, selectedArtifact],
  )

  // Keyboard gallery arrows
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (document.activeElement?.tagName || '').toUpperCase()
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return
      if (e.key === 'ArrowLeft') navigateGallery(-1)
      else if (e.key === 'ArrowRight') navigateGallery(1)
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [navigateGallery])

  const startNewProjectDraft = useCallback(
    (cloneFrom: RunState | null = null) => {
      setCompareMode(false)
      setDraftMode(true)
      setCurrentRun(null)
      setSelectedStageId(null)
      setSelectedArtifactUrl(null)
      setSelectedStages(new Set(stagesMeta.map((s) => s.id)))
      const rndSeed = Math.floor(Math.random() * 900000) + 100
      setSeed(rndSeed)

      if (cloneFrom) {
        setPrompt(cloneFrom.prompt || '')
        const baseName = (cloneFrom.name || cloneFrom.slug || 'postac').replace(/_tpose(_\d+)?$/i, '')
        setCharName(`${baseName}_tpose`)
        setVertNum(cloneFrom.vert_num || 10000)
        setRetopoMode(cloneFrom.retopo_mode === 'lato2' ? 'lato2' : 'face_adaptive')
        setPoseMode('t_pose')
        setD3dQuality(cloneFrom.d3d_quality === '1024' ? '1024' : '1536')
        if (Array.isArray(cloneFrom.anim_motions) && cloneFrom.anim_motions.length > 0) {
          setAnimMotions(cloneFrom.anim_motions.map((m) => ({ ...m })))
        }
        setDraftHint(`Skopiowano opis i ruchy z "${cloneFrom.name}" z poza T-pose. Kliknij Uruchom pipeline u gory!`)
      } else {
        setPrompt('')
        setCharName('')
        setVertNum(10000)
        setRetopoMode('face_adaptive')
        setPoseMode('t_pose')
        setD3dQuality('1024')
        setAnimMotions([{ name: 'walk', prompt: 'A game character walks forward calmly and stops in a relaxed idle stance.', duration: 3.0 }])
        setDraftHint('Tryb Nowego projektu (T-pose). Wpisz opis postaci u gory i kliknij Uruchom pipeline.')
      }
      window.scrollTo({ top: 0, behavior: 'smooth' })
      setTimeout(() => promptRef.current?.focus(), 80)
    },
    [stagesMeta],
  )

  const handleStartPipeline = async () => {
    const cleanPrompt = prompt.trim()
    if (!cleanPrompt) {
      promptRef.current?.focus()
      toast.warning({ title: 'Wpisz opis postaci', description: 'Pole promptu nie moze byc puste.' })
      throw new Error('Brak promptu')
    }
    const ordered = stagesMeta.map((s) => s.id).filter((id) => selectedStages.has(id))
    if (!ordered.length) {
      toast.warning({ title: 'Wybierz przynajmniej 1 etap' })
      throw new Error('Brak etapow')
    }
    const motions = sanitizeMotions(animMotions)
    const created = await api.createRun({
      name: charName.trim(),
      prompt: cleanPrompt,
      pose_mode: poseMode,
      d3d_quality: d3dQuality,
      anim_prompt: motions[0].prompt,
      anim_motions: motions,
      vert_num: vertNum,
      retopo_mode: retopoMode,
      seed,
      step_by_step: runMode === 'step',
      stages: ordered,
    })
    setDraftMode(false)
    setDraftHint(null)
    setCurrentRun(created)
    setRuns((prev) => [created, ...prev.filter((r) => r.id !== created.id)])
    setSelectedStageId(ordered[0])
    setSelectedArtifactUrl(null)
    toast.success({ title: `Uruchomiono "${created.name}"`, description: `Start od etapu ${ordered[0]} (${d3dQuality} / ${poseMode})` })
  }

  const handleApprove = async (stepMode: boolean) => {
    if (!currentRun) return
    if (!stepMode) setRunMode('auto')
    await api.approveRun(currentRun.id, {
      stage_id: selectedStageId,
      step_by_step: stepMode,
      d3d_quality: d3dQuality,
      anim_motions: sanitizeMotions(animMotions),
    })
    toast.success({
      title: stepMode ? 'Zatwierdzono — nastepny etap' : 'Tryb Full-Auto aktywny',
      description: 'Dual-GPU automatycznie rozdziela etapy na obie karty RTX 3090.',
    })
  }

  const handleRerunStage = async (stageId: string | null, cascade: boolean, randomSeed: boolean) => {
    if (!currentRun || !stageId) return
    const nextSeed = randomSeed ? Math.floor(Math.random() * 999999) + 1 : seed
    if (randomSeed) setSeed(nextSeed)
    const motions = sanitizeMotions(animMotions)
    try {
      await api.rerunStage(currentRun.id, stageId, {
        cascade,
        prompt: prompt.trim() || currentRun.prompt,
        pose_mode: poseMode,
        d3d_quality: d3dQuality,
        anim_prompt: motions[0].prompt,
        anim_motions: motions,
        vert_num: vertNum,
        retopo_mode: retopoMode,
        seed: nextSeed,
        step_by_step: runMode === 'step',
      })
      toast.info({ title: `Uruchomiono ${stageId}`, description: cascade ? 'Kaskadowo od tego etapu' : `Seed: ${nextSeed}` })
    } catch (err) {
      toast.error({ title: 'Nie udalo sie uruchomic etapu', description: String(err) })
    }
  }

  const handleChangeRunMode = async (next: RunMode) => {
    setRunMode(next)
    if (currentRun) {
      try {
        await api.setMode(currentRun.id, next === 'step')
      } catch {}
    }
  }

  const handleBlenderSend = async () => {
    if (!currentRun || !selectedStageId) return
    setBlenderBusy('send')
    try {
      const res = await api.blenderSend(currentRun.id, selectedStageId, selectedArtifact?.rel_path || null)
      toast.success({
        title: res.mode === 'launched_blender' ? 'Uruchomiono Blendera 4.2' : 'Otwarto w Blender MCP',
        description: `Zaladowano ${res.filename}`,
      })
    } catch (err) {
      toast.error({ title: 'Blad Blendera', description: String(err) })
    } finally {
      setBlenderBusy(null)
    }
  }

  const handleBlenderPull = async () => {
    if (!currentRun || !selectedStageId) return
    setBlenderBusy('pull')
    try {
      const res = await api.blenderPull(currentRun.id, selectedStageId)
      toast.success({ title: 'Pobrano model z Blendera', description: `Zapisano jako ${res.artifact.filename}` })
      await openRun(currentRun.id, selectedStageId)
    } catch (err) {
      toast.error({ title: 'Blad pobierania z Blendera', description: String(err) })
    } finally {
      setBlenderBusy(null)
    }
  }

  const handleCopyAiContext = async () => {
    if (!currentRun || !selectedStageId) return
    const last = selectedArtifact
    const filePath = last ? `./runs/${currentRun.id}/${last.rel_path}` : '(no file)'
    const msg = `Edytuj etap ${selectedStageId} w uruchomieniu ${currentRun.id} (plik: ${filePath}) przez MCP character-pipeline / Blender MCP: `
    try {
      await navigator.clipboard.writeText(msg)
      toast.success({ title: 'Skopiowano kontekst dla AI', description: 'Wklej go na czacie z dowolnym AI.' })
    } catch {
      window.prompt('Skopiuj kontekst dla AI:', msg)
    }
  }

  const toggleCompare = () => {
    if (compareMode) {
      setCompareMode(false)
      return
    }
    if (allNavItems.length < 2) return
    let rIdx = allNavItems.findIndex((it) => it.art.url === selectedArtifact?.url)
    if (rIdx < 0) rIdx = allNavItems.length - 1
    let lIdx = Math.max(0, rIdx - 1)
    if (lIdx === rIdx && allNavItems.length > 1) rIdx = 1
    setCompareLeftUrl(allNavItems[lIdx].art.url)
    setCompareRightUrl(allNavItems[rIdx].art.url)
    setCompareMode(true)
  }

  // Derived flags
  const gpu0Online = Boolean(statusData?.comfyui?.online)
  const gpu1Online = Boolean(statusData?.comfyui_gpu1?.online)
  const dualGpuReady = Boolean(statusData?.dual_gpu_ready)
  const activeRunIds = statusData?.active_run_ids || (statusData?.active_run_id ? [statusData.active_run_id] : [])
  const gpuSlots = statusData?.gpu_slots || {}
  const maxJobs = statusData?.max_concurrent_jobs || (dualGpuReady ? 2 : 1)
  const slotsFull = activeRunIds.length >= maxJobs

  const isCurrentRunning = Boolean(currentRun && currentRun.status === 'running')
  const isCurrentWaiting = Boolean(currentRun && currentRun.status === 'waiting_approval')
  const selectedStageObj = currentRun && selectedStageId ? currentRun.stages?.[selectedStageId] : null
  const hasRiggedCharacter = Boolean(
    currentRun?.stages?.['07_rig']?.artifacts?.some((a) => a.type === 'model3d'),
  )
  const stage08Artifacts = useMemo(
    () => (currentRun?.stages?.['08_anim']?.artifacts || []).filter((a) => a.ext === '.fbx'),
    [currentRun],
  )
  const hasBlenderFile = Boolean(
    selectedStageObj && (selectedStageObj.artifacts || []).some((a) => a.type === 'model3d' || a.ext === '.blend'),
  )
  const hasNextStage = Boolean(
    currentRun &&
      ((currentRun.pending_stages && currentRun.pending_stages.length > 0) ||
        (selectedStageId && stagesMeta.findIndex((s) => s.id === selectedStageId) < stagesMeta.length - 1)),
  )

  const g0 = statusData?.gpus?.find((g) => g.index === 0) || statusData?.gpus?.[0]
  const g1 = statusData?.gpus?.find((g) => g.index === 1) || statusData?.gpus?.[1]
  const rs = statusData?.readiness_summary
  const batchQueue = statusData?.batch_queue
  const selectedMeta = stagesMeta.find((s) => s.id === selectedStageId)

  const renderGpuPillText = (idx: number, gpu: typeof g0, worker: StatusResponse['comfyui'] | undefined) => {
    const port = idx === 0 ? 8189 : 8190
    const busy = worker?.busy_stage_id || (worker?.busy_run_id ? 'praca' : null)
    const vram = gpu ? `${(gpu.vram_used_mb / 1024).toFixed(1)}/${(gpu.vram_total_mb / 1024).toFixed(0)}GB` : '--'
    const util = gpu ? `${gpu.util_pct}%` : ''
    const stateStr = !worker?.online ? 'off' : busy || 'idle'
    return `GPU${idx} :${port} · ${vram} ${util} · ${stateStr}`
  }

  return (
    <>
      <GlassStyles />
      <GlassToaster side="bottom" align="end" title="Avatar-Anything" labels={{ less: t.toastLess, clear: t.toastClear }} />
      {/* Real DOM luminous orbs & architectural grid so dom-snapshot.ts refracts them through glass bezels */}
      <div className="lg-studio-backdrop" aria-hidden>
        <div className="lg-orb lg-orb-sky" />
        <div className="lg-orb lg-orb-amber" />
        <div className="lg-orb lg-orb-violet" />
        <div className="lg-orb lg-orb-teal" />
        <div className="lg-refract-grid" />
      </div>

      <div className="mx-auto flex max-w-[1800px] flex-col gap-4 px-4 pt-4 pb-8">
        {/* ================= TOPBAR (Liquid Glass Card) ================= */}
        <GlassCard tint={0.58} blur={12} optics={STUDIO_CARD_OPTICS} className="rounded-[26px]! px-4 py-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <img
                src="/static/logo.png"
                alt="Avatar-Anything"
                className="size-10 shrink-0 rounded-2xl object-cover shadow-lg ring-1 ring-white/20"
              />
              <div>
                <div className="flex items-center gap-2.5">
                  <h1 className="text-[17px] font-bold tracking-tight">{t.appTitle}</h1>
                  {dualGpuReady && (
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/50 bg-emerald-500/18 px-2.5 py-0.5 font-mono-code text-[10.5px] font-bold tracking-wide text-emerald-700 shadow-sm dark:bg-emerald-500/22 dark:text-emerald-300">
                      <span className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.9)]" />
                      DUAL-GPU
                    </span>
                  )}
                </div>
                <p className="text-xs opacity-65">{t.appSubtitle}</p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {rs && (
                <span className={`lg-pill ${rs.red > 0 ? 'lg-pill-err' : rs.yellow > 0 ? 'lg-pill-warn' : 'lg-pill-ok'}`}>
                  {t.readiness} {rs.green}/{rs.total}
                </span>
              )}

              <span
                className={`lg-pill ${!gpu0Online ? 'lg-pill-err' : statusData?.comfyui?.busy_run_id ? 'lg-pill-warn' : 'lg-pill-ok'}`}
                title={g0 ? `${g0.name} · ${g0.temp_c}°C` : 'GPU0'}
              >
                <Cpu className="size-3.5" />
                {renderGpuPillText(0, g0, statusData?.comfyui)}
              </span>

              <span
                className={`lg-pill ${!gpu1Online ? '' : statusData?.comfyui_gpu1?.busy_run_id ? 'lg-pill-warn' : 'lg-pill-ok'}`}
                title={g1 ? `${g1.name} · ${g1.temp_c}°C` : 'GPU1'}
              >
                <Cpu className="size-3.5" />
                {renderGpuPillText(1, g1, statusData?.comfyui_gpu1)}
              </span>

              <span className={`lg-pill ${statusData?.blender_mcp?.online ? 'lg-pill-ok' : ''}`}>
                Blender {statusData?.blender_mcp?.online ? `:${statusData.blender_mcp.port}` : 'off'}
              </span>

              <GlassButton
                size="sm"
                pull={false}
                material="tinted"
                className="bg-emerald-500/90 text-white"
                icon={<Sparkles />}
                onClick={() => setMcpDialogOpen(true)}
              >
                MCP (AI)
              </GlassButton>

              {!(gpu0Online && gpu1Online) && (
                <GlassButton
                  size="sm"
                  pull={false}
                  icon={<Zap />}
                  onClick={async () => {
                    await api.startComfy('all')
                    toast.info({ title: t.startingDualGpuTitle, description: t.startingDualGpuDesc })
                    setTimeout(refreshStatus, 3500)
                  }}
                >
                  {t.startDualGpu}
                </GlassButton>
              )}

              {!statusData?.blender_mcp?.online && (
                <GlassButton
                  size="sm"
                  pull={false}
                  icon={<Box />}
                  onClick={async () => {
                    await api.startBlender()
                    toast.info({ title: t.startingBlenderTitle })
                    setTimeout(refreshStatus, 3000)
                  }}
                >
                  Blender
                </GlassButton>
              )}

              <GlassTabs<ThemeMode>
                aria-label="Theme"
                size="sm"
                value={theme}
                onValueChange={setTheme}
                options={[
                  { value: 'dark', label: t.themeDark, icon: <Moon /> },
                  { value: 'light', label: t.themeLight, icon: <Sun /> },
                ]}
              />

              {/* Top-Right Language Switcher (Auto-detected + Manual Override) */}
              <label className="lg-pill relative h-8! cursor-pointer gap-1.5! px-2.5!" title={t.languageLabel}>
                <Globe className="size-3.5 shrink-0 text-sky-500 dark:text-sky-400" />
                <select
                  aria-label={t.languageLabel}
                  value={lang}
                  onChange={(e) => setLang(e.target.value as LangCode)}
                  className="cursor-pointer bg-transparent pr-1 text-[11.5px] font-semibold outline-none dark:text-white"
                >
                  {SUPPORTED_LANGUAGES.map((opt) => (
                    <option key={opt.code} value={opt.code} className="bg-slate-900 text-white">
                      {opt.nativeName}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>
        </GlassCard>

        {/* ================= AUTOMATED FULL-DAY BATCH QUEUE BANNER ================= */}
        {batchQueue && (batchQueue.queued_count > 0 || batchQueue.paused) && (
          <GlassCard
            tint={0.58}
            blur={10}
            optics={STUDIO_CARD_OPTICS}
            className="rounded-[20px]! border-sky-400/40! px-4 py-2.5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2.5">
              <div className="flex flex-wrap items-center gap-2.5 text-sm">
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-mono-code text-[11px] font-bold ${
                    batchQueue.paused ? 'bg-amber-400 text-neutral-950' : 'bg-sky-500 text-white'
                  }`}
                >
                  <ListOrdered className="size-3.5" />
                  {batchQueue.paused ? t.queuePausedBadge : t.queueAutoBadge}
                </span>
                <span className="font-medium">
                  {t.queueRemaining} <strong>{batchQueue.queued_count}</strong>
                  {batchQueue.next_name ? ` · ${t.queueNextUnit} ${batchQueue.next_name}` : ''}
                </span>
              </div>
              <div className="flex items-center gap-2">
                {batchQueue.paused ? (
                  <GlassButton
                    size="sm"
                    pull={false}
                    material="tinted"
                    className="bg-emerald-500 text-white"
                    icon={<Play />}
                    onClick={async () => {
                      await api.queueResume()
                      toast.success({ title: t.queueResumedToast })
                      refreshStatus()
                    }}
                  >
                    {t.queueResume}
                  </GlassButton>
                ) : (
                  <GlassButton
                    size="sm"
                    pull={false}
                    icon={<Pause />}
                    onClick={async () => {
                      await api.queuePause()
                      toast.info({ title: t.queuePausedToast, description: t.queuePausedDesc })
                      refreshStatus()
                    }}
                  >
                    {t.queuePauseAfter}
                  </GlassButton>
                )}
                {batchQueue.queued_count > 0 && (
                  <GlassButton
                    size="sm"
                    pull={false}
                    icon={<X />}
                    onClick={async () => {
                      await api.queueClear()
                      toast.warning({ title: t.queueClearedToast })
                      refreshStatus()
                      refreshRuns(false)
                    }}
                  >
                    {t.queueClear}
                  </GlassButton>
                )}
              </div>
            </div>
          </GlassCard>
        )}

        {/* ================= LIVE AI / MCP COLLAB BANNER ================= */}
        {aiBannerMsg && (
          <GlassCard
            tint={0.58}
            blur={10}
            optics={STUDIO_CARD_OPTICS}
            className="rounded-[20px]! border-emerald-400/40! px-4 py-2.5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5 text-sm">
                <span className="rounded-full bg-emerald-500 px-2.5 py-0.5 font-mono-code text-[11px] font-bold text-neutral-950">
                  AI · MCP LIVE
                </span>
                <span className="font-medium">{aiBannerMsg}</span>
              </div>
              <GlassButton size="sm" pull={false} icon={<X />} onClick={() => setAiBannerMsg(null)}>
                {t.close}
              </GlassButton>
            </div>
          </GlassCard>
        )}

        {/* ================= COMMAND COMPOSER (Liquid Glass Card) ================= */}
        <GlassCard tint={0.58} blur={12} optics={STUDIO_CARD_OPTICS} className="rounded-[28px]! p-4">
          <div className="flex flex-col gap-3.5">
            <div className="grid grid-cols-1 gap-3.5 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1.45fr)_auto] xl:items-end">
              {/* Prompt textarea */}
              <div className="flex flex-col gap-1.5">
                <label htmlFor="lg-prompt" className="text-xs font-semibold opacity-75">
                  {t.promptLabel}
                </label>
                <textarea
                  ref={promptRef}
                  id="lg-prompt"
                  rows={3}
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder={t.promptPlaceholder}
                  className="lg-well min-h-[84px] w-full resize-y rounded-2xl px-3.5 py-2.5 text-[13.5px] leading-snug outline-none"
                />
              </div>

              {/* Liquid Glass Traveling-Lens Controls + Name + Sliders */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div className="flex min-w-0 flex-col gap-1.5">
                  <span className="text-xs font-semibold opacity-75">{t.charNameLabel}</span>
                  <GlassInput
                    size="sm"
                    clearable={false}
                    value={charName}
                    onValueChange={(v) => setCharName(v)}
                    placeholder="knight_01"
                    className="w-full min-w-0 shrink"
                    inputClassName="min-w-0 w-full"
                  />
                  <div className="mt-1 flex min-w-0 items-center gap-2">
                    <div className="min-w-0 flex-1 overflow-hidden">
                      <GlassInput
                        size="sm"
                        type="number"
                        value={String(seed)}
                        onValueChange={(v) => {
                          const n = parseInt(v, 10)
                          if (!Number.isNaN(n)) setSeed(n)
                        }}
                        clearable={false}
                        start={<span className="font-mono-code text-[11px] opacity-60">seed</span>}
                        className="w-full min-w-0 shrink"
                        inputClassName="min-w-0 w-full"
                      />
                    </div>
                    <GlassButton
                      size="sm"
                      pull={false}
                      className="shrink-0"
                      aria-label={t.randomSeedLabel}
                      icon={<Dices />}
                      onClick={() => setSeed(Math.floor(Math.random() * 999999) + 1)}
                    />
                  </div>
                </div>

                <div className="flex flex-col gap-2">
                  <div className="flex flex-col gap-1">
                    <span className="text-xs font-semibold opacity-75">{t.poseLabel}</span>
                    <GlassTabs<PoseMode>
                      aria-label={t.poseLabel}
                      size="sm"
                      value={poseMode}
                      onValueChange={setPoseMode}
                      options={[
                        { value: 't_pose', label: 'T-pose' },
                        { value: 'a_pose_wide', label: 'A-pose 45°' },
                      ]}
                    />
                  </div>
                  <div className="flex flex-col gap-1">
                    <span className="text-xs font-semibold opacity-75">{t.d3dLabel}</span>
                    <GlassTabs<D3dQuality>
                      aria-label={t.d3dLabel}
                      size="sm"
                      value={d3dQuality}
                      onValueChange={setD3dQuality}
                      options={[
                        { value: '1024', label: t.d3dFast },
                        { value: '1536', label: t.d3dHero },
                      ]}
                    />
                  </div>
                </div>

                <div className="flex flex-col gap-2">
                  <div className="flex flex-col gap-1">
                    <span className="text-xs font-semibold opacity-75">{t.retopoLabel}</span>
                    <GlassTabs<RetopoMode>
                      aria-label={t.retopoLabel}
                      size="sm"
                      value={retopoMode}
                      onValueChange={setRetopoMode}
                      options={[
                        { value: 'face_adaptive', label: 'Face-Priority' },
                        { value: 'lato2', label: 'LATO.2' },
                      ]}
                    />
                  </div>
                  <div className="pt-0.5">
                    <RangeSlider
                      label={t.verticesLabel}
                      size="sm"
                      theme={theme}
                      color="#3291FF"
                      min={500}
                      max={retopoMode === 'lato2' ? 5000 : 25000}
                      step={500}
                      value={retopoMode === 'lato2' ? Math.min(5000, vertNum) : vertNum}
                      onChange={(v) => setVertNum(v)}
                      showValue
                    />
                  </div>
                </div>
              </div>

              {/* Hero Action Controls */}
              <div className="flex flex-col items-stretch gap-2 xl:min-w-[235px]">
                <GlassButton
                  material="tinted"
                  size="md"
                  pull={false}
                  className="w-full justify-center bg-[#0088ff] text-white"
                  disabled={slotsFull || startingRun}
                  icon={startingRun ? <Loader2 className="animate-spin" /> : <Wand2 />}
                  onClick={async () => {
                    setStartingRun(true)
                    try {
                      await handleStartPipeline()
                    } catch {
                      // Toast already shown in handleStartPipeline
                    } finally {
                      setStartingRun(false)
                    }
                  }}
                >
                  {startingRun ? t.startingPipeline : t.startPipeline}
                </GlassButton>

                <GlassTabs<RunMode>
                  aria-label={t.startPipeline}
                  size="sm"
                  className="w-full justify-center"
                  value={runMode}
                  onValueChange={handleChangeRunMode}
                  options={[
                    { value: 'step', label: t.modeStep },
                    { value: 'auto', label: t.modeAuto },
                  ]}
                />

                <GlassButton
                  size="sm"
                  pull={false}
                  material="tinted"
                  className="w-full justify-center bg-red-500/85 text-white"
                  disabled={!isCurrentRunning && activeRunIds.length === 0}
                  icon={<Square />}
                  onClick={async () => {
                    await api.cancelRun(currentRun?.id || null)
                    toast.warning({ title: t.stopSentToast })
                  }}
                >
                  {t.stopGpu} ({activeRunIds.length}/{maxJobs} GPU)
                </GlassButton>
              </div>
            </div>

            {/* Multi-Motion HY-Motion Editor */}
            <MotionsEditor
              motions={animMotions}
              onChange={setAnimMotions}
              hasExistingRun={Boolean(currentRun)}
              canRunStage08={Boolean(currentRun && !isCurrentRunning && !slotsFull)}
              onRunStage08={() => {
                if (!currentRun) return
                selectStage('08_anim')
                handleRerunStage('08_anim', false, false)
              }}
            />
          </div>
        </GlassCard>

        {/* ================= 3-COLUMN WORKSPACE ================= */}
        <main className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[260px_290px_minmax(0,1fr)]">
          {/* COLUMN 1: PROJECTS SIDEBAR */}
          <GlassCard tint={0.58} blur={12} optics={STUDIO_CARD_OPTICS} className="rounded-[26px]! p-3">
            <div className="mb-2.5 flex items-center justify-between gap-2 px-1">
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-bold">{t.projectsTitle}</h2>
                <span className="lg-pill h-6! px-2! text-[11px]!">{runs.length}</span>
              </div>
              <GlassButton
                size="sm"
                pull={false}
                aria-label={t.refreshProjects}
                icon={<RefreshCw />}
                onClick={() => refreshRuns(false)}
              />
            </div>

            <div className="mb-3">
              <GlassButton
                size="sm"
                pull={false}
                material="tinted"
                className="w-full justify-center bg-[#0088ff] text-white"
                icon={<FolderPlus />}
                onClick={() => startNewProjectDraft(null)}
              >
                {t.newProjectBtn}
              </GlassButton>
            </div>

            <ul className="flex max-h-[700px] flex-col gap-2 overflow-y-auto pr-0.5">
              {runs.length === 0 && (
                <li className="rounded-2xl border border-dashed border-black/15 p-4 text-center text-xs opacity-65 dark:border-white/15">
                  {t.noProjects}
                </li>
              )}
              {runs.map((r) => {
                const isActive = currentRun?.id === r.id
                const thumb = r.stages?.['01_concept']?.artifacts?.find((a) => a.type === 'image')
                const stVals = Object.values(r.stages || {})
                const doneCnt = stVals.filter((s) => s.status === 'done' || s.status === 'waiting_approval').length
                const gpuSlot = gpuSlots[r.id]

                return (
                  <li
                    key={r.id}
                    onClick={() => openRun(r.id)}
                    className={`cursor-pointer rounded-2xl border p-2.5 transition-all ${
                      isActive
                        ? 'border-sky-500/70 bg-sky-500/12 shadow-sm dark:border-sky-400/60 dark:bg-sky-500/18'
                        : 'border-black/8 bg-white/35 hover:border-black/20 hover:bg-white/55 dark:border-white/10 dark:bg-white/5 dark:hover:border-white/22 dark:hover:bg-white/10'
                    }`}
                  >
                    <div className="flex items-start gap-2.5">
                      <div className="flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-black/10 bg-black/40 font-mono-code text-xs font-bold text-amber-400 dark:border-white/12">
                        {thumb ? (
                          <img src={thumb.url} alt={r.name} loading="lazy" className="size-full object-cover" />
                        ) : (
                          (r.name || '3D').slice(0, 2).toUpperCase()
                        )}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-[13px] font-semibold" title={r.name}>
                          {r.name || r.id}
                        </div>
                        <div className="truncate text-[11px] opacity-60" title={r.prompt}>
                          {r.prompt}
                        </div>
                        <div className="mt-1 flex flex-wrap items-center gap-1 font-mono-code text-[10px]">
                          <span className="rounded-full border border-emerald-500/35 bg-emerald-500/12 px-1.5 py-0.5 text-emerald-600 dark:text-emerald-300">
                            {r.pose_mode === 'a_pose_wide' ? 'A-pose' : r.pose_mode === 'creature_neutral' ? t.poseAnimal : 'T-pose'}
                          </span>
                          <span className="rounded-full border border-black/10 bg-black/5 px-1.5 py-0.5 opacity-80 dark:border-white/12 dark:bg-white/8">
                            D3D {r.d3d_quality || '1536'}
                          </span>
                          {gpuSlot !== undefined && (
                            <span className="rounded-full border border-amber-500/50 bg-amber-500/20 px-1.5 py-0.5 font-bold text-amber-600 dark:text-amber-300">
                              GPU{gpuSlot}
                            </span>
                          )}
                          <span className="opacity-60">
                            {doneCnt}/{stVals.length || 10} · {formatRunDate(r.created_at)}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="mt-2 flex items-center justify-between gap-2">
                      <span className={`lg-pill h-5! px-2! text-[10.5px]! ${badgeToneClass(r.status)}`}>
                        {statusLabel(r.status)}
                      </span>
                      <button
                        type="button"
                        onClick={(ev) => {
                          ev.stopPropagation()
                          startNewProjectDraft(r)
                        }}
                        className="cursor-pointer rounded-full border border-black/12 bg-white/50 px-2.5 py-0.5 text-[11px] font-medium transition hover:bg-white/80 dark:border-white/14 dark:bg-white/10 dark:hover:bg-white/20"
                      >
                        {t.cloneToTpose}
                      </button>
                    </div>
                  </li>
                )
              })}
            </ul>
          </GlassCard>

          {/* COLUMN 2: 10-STAGE PIPELINE CHECKLIST */}
          <GlassCard tint={0.58} blur={12} optics={STUDIO_CARD_OPTICS} className="rounded-[26px]! p-3">
            <div className="mb-2.5 flex items-center justify-between gap-2 px-1">
              <div className="flex items-center gap-1.5">
                <Layers className="size-4 text-sky-500 dark:text-sky-400" />
                <h2 className="text-sm font-bold">{t.stagesTitle}</h2>
              </div>
              <GlassButtonGroup size="sm" material="clear" aria-label={t.stagesTitle}>
                <GlassButtonGroupItem onClick={() => setSelectedStages(new Set(stagesMeta.map((s) => s.id)))}>
                  {t.selectAll}
                </GlassButtonGroupItem>
                <GlassButtonGroupSeparator />
                <GlassButtonGroupItem onClick={() => setSelectedStages(new Set())}>{t.clearAll}</GlassButtonGroupItem>
              </GlassButtonGroup>
            </div>

            <ul className="flex flex-col gap-2">
              {stagesMeta.map((meta) => {
                const st = currentRun?.stages?.[meta.id]
                const status = st?.status || 'pending'
                const arts = st?.artifacts || []
                const prog = stageProgress[meta.id]
                const rdy = readiness[meta.id] || { level: 'yellow', summary: t.checking }
                const isSelected = selectedStageId === meta.id
                const isChecked = selectedStages.has(meta.id)
                const ledColor =
                  rdy.level === 'green'
                    ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.75)]'
                    : rdy.level === 'yellow'
                      ? 'bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.75)]'
                      : 'bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.75)]'

                return (
                  <li
                    key={meta.id}
                    onClick={() => selectStage(meta.id)}
                    title={`${meta.name}: ${rdy.summary}`}
                    className={`grid cursor-pointer grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-2 rounded-2xl border px-2.5 py-2 transition-all ${
                      isSelected
                        ? 'border-sky-500/75 bg-sky-500/14 shadow-sm dark:border-sky-400/65 dark:bg-sky-500/18'
                        : status === 'running' || status === 'waiting_approval'
                          ? 'border-amber-500/55 bg-amber-500/10'
                          : status === 'done'
                            ? 'border-emerald-500/30 bg-white/35 hover:bg-white/55 dark:bg-white/5 dark:hover:bg-white/10'
                            : status === 'error'
                              ? 'border-red-500/55 bg-red-500/10'
                              : 'border-black/8 bg-white/30 hover:bg-white/50 dark:border-white/10 dark:bg-white/4 dark:hover:bg-white/10'
                    }`}
                  >
                    <div onClick={(e) => e.stopPropagation()} className="flex items-center">
                      <Checkbox
                        size="sm"
                        label=""
                        theme={theme}
                        color="#3291FF"
                        checked={isChecked}
                        onChange={(checked) => {
                          setSelectedStages((prev) => {
                            const next = new Set(prev)
                            if (checked) next.add(meta.id)
                            else next.delete(meta.id)
                            return next
                          })
                        }}
                      />
                    </div>

                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 text-[12.5px] font-semibold">
                        <span className={`inline-block size-2 shrink-0 rounded-full ${ledColor}`} />
                        <span className="font-mono-code text-[10.5px] opacity-55">{meta.num}</span>
                        <span className="truncate">{meta.name}</span>
                      </div>
                      <div className="truncate text-[10.5px] opacity-65">
                        {meta.tool}
                        {arts.length > 0 ? ` (${arts.length})` : ''}
                      </div>
                      {st?.detail && st.detail !== 'Waiting' ? (
                        <div className="font-mono-code mt-0.5 truncate text-[10px] opacity-70">{st.detail}</div>
                      ) : (
                        <div
                          className={`mt-0.5 truncate text-[10px] ${
                            rdy.level === 'green'
                              ? 'text-emerald-600 dark:text-emerald-400'
                              : rdy.level === 'yellow'
                                ? 'text-amber-600 dark:text-amber-400'
                                : 'text-red-500'
                          }`}
                        >
                          {rdy.summary}
                        </div>
                      )}
                      {status === 'running' && prog && (
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-black/15 dark:bg-white/12">
                          <div
                            className="h-full w-full origin-left rounded-full bg-gradient-to-r from-sky-400 to-blue-500 transition-transform duration-150"
                            style={{ transform: `scaleX(${Math.max(0.03, Math.min(1, prog.percent / 100))})` }}
                          />
                        </div>
                      )}
                    </div>

                    <span className={`lg-pill h-5! px-2! text-[10px]! ${badgeToneClass(status)}`}>
                      {status === 'running' && prog ? `${prog.percent}%` : statusLabel(status)}
                    </span>
                  </li>
                )
              })}
            </ul>
          </GlassCard>

          {/* COLUMN 3: HERO 3D VIEWPORT + ARTIFACTS + LOGS */}
          <div className="flex min-w-0 flex-col gap-4">
            <GlassCard tint={0.58} blur={12} optics={STUDIO_CARD_OPTICS} className="rounded-[28px]! p-4">
              {/* Viewport Header Bar */}
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2.5">
                <div className="min-w-0">
                  <h2 className="truncate text-[15px] font-bold">
                    {compareMode
                      ? t.compareTitle
                      : selectedMeta
                        ? `${t.stagePrefix} ${selectedMeta.num}: ${selectedMeta.name} (${selectedMeta.tool})`
                        : t.livePreview}
                  </h2>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <GlassButtonGroup size="sm" material="clear" aria-label={t.stagesTitle}>
                    <GlassButtonGroupItem
                      disabled={allNavItems.length < 2}
                      className={compareMode ? 'text-sky-500 dark:text-sky-400' : ''}
                      onClick={toggleCompare}
                    >
                      <Columns2 /> {compareMode ? t.compareClose : t.compareOpen}
                    </GlassButtonGroupItem>
                    <GlassButtonGroupSeparator />
                    <GlassButtonGroupItem
                      disabled={!selectedStageId || isCurrentRunning || slotsFull}
                      onClick={() => handleRerunStage(selectedStageId, false, false)}
                    >
                      <RotateCw /> {t.rerun}
                    </GlassButtonGroupItem>
                    <GlassButtonGroupItem
                      disabled={!selectedStageId || isCurrentRunning || slotsFull}
                      onClick={() => handleRerunStage(selectedStageId, false, true)}
                    >
                      <Dices /> {t.newSeed}
                    </GlassButtonGroupItem>
                    <GlassButtonGroupItem
                      disabled={!selectedStageId || isCurrentRunning || slotsFull}
                      onClick={() => handleRerunStage(selectedStageId, true, false)}
                    >
                      <Play /> {t.fromThisStage}
                    </GlassButtonGroupItem>
                  </GlassButtonGroup>

                  <GlassButton
                    size="sm"
                    pull={false}
                    material="tinted"
                    className="bg-emerald-500 text-white"
                    disabled={!selectedStageId || isCurrentRunning || !hasNextStage || slotsFull || approvingRun}
                    icon={approvingRun ? <Loader2 className="animate-spin" /> : <Check />}
                    onClick={async () => {
                      setApprovingRun(true)
                      try {
                        await handleApprove(runMode === 'step')
                      } finally {
                        setApprovingRun(false)
                      }
                    }}
                  >
                    {approvingRun ? t.approving : t.approveNext}
                  </GlassButton>

                  <GlassButton
                    size="sm"
                    pull={false}
                    disabled={!selectedStageId || isCurrentRunning || !hasNextStage || slotsFull}
                    icon={<FastForward />}
                    onClick={() => handleApprove(false)}
                  >
                    {t.finishAuto}
                  </GlassButton>

                  {selectedArtifact && (
                    <a href={selectedArtifact.url} download={selectedArtifact.filename} className="no-underline">
                      <GlassButton size="sm" pull={false} icon={<Download />}>
                        {t.download}
                      </GlassButton>
                    </a>
                  )}
                </div>
              </div>

              {/* Approval & Blender MCP Roundtrip Strip */}
              {selectedStageId && !isCurrentRunning && (isCurrentWaiting || stageArtifacts.length > 0) && (
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2 text-xs">
                  <span className="font-medium">
                    {isCurrentWaiting && currentRun?.pending_stages?.length
                      ? fmt(t.pauseBannerWait, { stage: currentRun.waiting_stage_id || '', next: currentRun.pending_stages[0] })
                      : fmt(t.pauseBannerReady, { stage: selectedStageId })}
                  </span>
                  <GlassButtonGroup size="sm" material="clear" aria-label="Blender & AI">
                    <GlassButtonGroupItem
                      disabled={!hasBlenderFile || blenderBusy !== null}
                      onClick={handleBlenderSend}
                    >
                      <Send /> {blenderBusy === 'send' ? t.openingBlender : t.openInBlender}
                    </GlassButtonGroupItem>
                    <GlassButtonGroupSeparator />
                    <GlassButtonGroupItem
                      disabled={blenderBusy !== null}
                      onClick={handleBlenderPull}
                    >
                      <Upload /> {blenderBusy === 'pull' ? t.pullingBlender : t.pullFromBlender}
                    </GlassButtonGroupItem>
                    <GlassButtonGroupSeparator />
                    <GlassButtonGroupItem onClick={handleCopyAiContext}>
                      <Copy /> {t.copyForAi}
                    </GlassButtonGroupItem>
                  </GlassButtonGroup>
                </div>
              )}

              {/* Interactive Three.js 3D & 2D Viewport */}
              <Viewport3D
                artifact={selectedArtifact}
                allItems={allNavItems}
                compareMode={compareMode}
                compareLeftUrl={compareLeftUrl}
                compareRightUrl={compareRightUrl}
                onChangeComparePair={(l, r) => {
                  setCompareLeftUrl(l)
                  setCompareRightUrl(r)
                }}
                onNavigate={navigateGallery}
                canApproveFs={Boolean(isCurrentWaiting && hasNextStage && !isCurrentRunning && !slotsFull)}
                onApproveFs={() => handleApprove(runMode === 'step')}
                draftBannerHtml={draftHint}
                runId={currentRun?.id || null}
                selectedStageId={selectedStageId}
                hasRiggedCharacter={hasRiggedCharacter}
                stage08Artifacts={stage08Artifacts}
                onSelectArtifactUrl={(url) => setSelectedArtifactUrl(url)}
              />

              {/* Artifact Strip */}
              {stageArtifacts.length > 0 && (
                <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
                  {stageArtifacts.map((art) => {
                    const active = selectedArtifact?.url === art.url
                    return (
                      <button
                        key={art.rel_path}
                        type="button"
                        onClick={() => {
                          if (compareMode) {
                            setCompareRightUrl(art.url)
                          } else {
                            setSelectedArtifactUrl(art.url)
                          }
                        }}
                        title={art.filename}
                        className={`flex cursor-pointer flex-col gap-1.5 rounded-2xl border p-2 text-left transition-all ${
                          active
                            ? 'border-sky-500/80 bg-sky-500/14 shadow-sm'
                            : 'border-black/10 bg-white/40 hover:border-black/25 dark:border-white/12 dark:bg-white/6 dark:hover:border-white/25'
                        }`}
                      >
                        <div
                          className={`flex h-[84px] w-full flex-col items-center justify-center gap-1 overflow-hidden rounded-xl font-mono-code text-xs font-bold ${
                            art.type === 'image'
                              ? 'bg-black/70 text-sky-400'
                              : art.ext === '.glb' || art.ext === '.gltf'
                                ? 'bg-gradient-to-br from-sky-500/20 via-indigo-500/15 to-cyan-500/20 text-sky-600 dark:text-sky-300'
                                : art.ext === '.fbx'
                                  ? 'bg-gradient-to-br from-violet-500/20 via-purple-500/15 to-fuchsia-500/20 text-violet-600 dark:text-violet-300'
                                  : 'bg-gradient-to-br from-amber-500/20 via-orange-500/15 to-yellow-500/20 text-amber-700 dark:text-amber-300'
                          }`}
                        >
                          {art.type === 'image' ? (
                            <img src={art.url} alt={art.label} className="size-full object-cover" />
                          ) : (
                            <>
                              <FileBox className="size-5 opacity-85" />
                              <span>{art.ext.replace('.', '').toUpperCase()}</span>
                            </>
                          )}
                        </div>
                        <div className="truncate text-xs font-medium">{art.label || art.filename}</div>
                        <div className="flex items-center justify-between font-mono-code text-[10px] opacity-60">
                          <span>{art.type}</span>
                          <span>{art.size_kb} KB</span>
                        </div>
                      </button>
                    )
                  })}
                </div>
              )}
            </GlassCard>

            {/* LIVE EXECUTION LOGS */}
            <GlassCard tint={0.58} blur={12} optics={STUDIO_CARD_OPTICS} className="rounded-[26px]! p-4">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Terminal className="size-4 text-sky-500 dark:text-sky-400" />
                  <h2 className="text-sm font-bold">{t.liveLogsTitle}</h2>
                </div>
                <span className="lg-pill h-6! px-2.5! text-[11px]!">{activeProgressText === 'Bezczynny' ? t.idleStatus : activeProgressText}</span>
              </div>
              <pre
                ref={logRef}
                className="font-mono-code m-0 h-[190px] overflow-y-auto rounded-2xl border border-black/10 bg-black/80 p-3 text-[11.5px] leading-relaxed text-neutral-200 whitespace-pre-wrap break-words dark:border-white/10"
              >
                {currentRun?.logs?.length ? currentRun.logs.join('\n') : t.readyToWork}
              </pre>
            </GlassCard>
          </div>
        </main>
      </div>

      {/* Refracting Liquid Glass MCP Modal */}
      <McpDialog open={mcpDialogOpen} onOpenChange={setMcpDialogOpen} mcpInfo={statusData?.mcp || null} />
    </>
  )
}
