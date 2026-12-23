export type PoseMode = 't_pose' | 'a_pose_wide' | 'creature_neutral'
export type D3dQuality = '1024' | '1536'
export type RetopoMode = 'face_adaptive' | 'lato2'
export type RunMode = 'step' | 'auto'
export type ThemeMode = 'dark' | 'light'

export interface StageMeta {
  id: string
  num: string
  name: string
  tool: string
  kind: 'image' | 'mesh' | 'anim'
}

export interface Artifact {
  label: string
  filename: string
  rel_path: string
  url: string
  type: 'image' | 'model3d' | 'file'
  ext: string
  size_kb: number
  created_at?: number
}

export interface StageState extends StageMeta {
  enabled: boolean
  status: 'pending' | 'running' | 'waiting_approval' | 'done' | 'error' | 'skipped' | 'cancelled'
  detail?: string
  elapsed_s?: number | null
  error?: string | null
  artifacts: Artifact[]
  started_at?: number
  finished_at?: number
}

export interface MotionItem {
  name: string
  prompt: string
  duration: number
}

export interface ProjectFolder {
  id: string
  name: string
  created_at: number
  updated_at?: number
}

export interface RunState {
  id: string
  name: string
  slug: string
  prompt: string
  folder_id?: string | null
  pose_mode?: PoseMode
  d3d_quality?: D3dQuality
  anim_prompt?: string
  anim_motions?: MotionItem[]
  vert_num?: number
  retopo_mode?: RetopoMode
  seed?: number
  step_by_step?: boolean
  pending_stages?: string[]
  waiting_stage_id?: string | null
  status: string
  created_at?: number
  latest_artifact?: (Artifact & { stage_id: string }) | null
  stages: Record<string, StageState>
  logs?: string[]
}

export interface GpuInfo {
  index: number
  name: string
  vram_used_mb: number
  vram_total_mb: number
  util_pct: number
  temp_c: number
}

export interface WorkerInfo {
  online: boolean
  url: string
  busy_run_id?: string | null
  busy_stage_id?: string | null
  last_stage?: string | null
}

export interface ReadinessItem {
  level: 'green' | 'yellow' | 'red'
  summary: string
  missing: string[]
  waiting: string[]
}

export interface McpInfo {
  online: boolean
  http_url: string
  stdio_python: string
  stdio_script: string
  last_ai_event?: {
    tool?: string
    summary?: string
    note?: string
    actor?: string
    run_id?: string | null
    stage_id?: string | null
    ts?: number
  } | null
}

export interface BatchQueueStatus {
  paused: boolean
  active_run_id: string | null
  queued_ids: string[]
  queued_names: string[]
  queued_count: number
  next_name: string | null
}

export interface StatusResponse {
  comfyui: WorkerInfo
  comfyui_gpu1?: WorkerInfo
  dual_gpu_ready?: boolean
  max_concurrent_jobs?: number
  gpu_slots?: Record<string, number>
  mcp?: McpInfo
  blender_mcp: { online: boolean; port: number }
  lato2_ready: boolean
  workflows_count: number
  active_run_id: string | null
  active_run_ids?: string[]
  batch_queue?: BatchQueueStatus
  gpus: GpuInfo[]
  stages_meta: StageMeta[]
  readiness: Record<string, ReadinessItem>
  readiness_summary: { green: number; yellow: number; red: number; total: number }
}

export interface NavItem {
  stageId: string
  stageNum: string
  stageName: string
  art: Artifact
}

export interface StageProgressEvent {
  run_id: string
  stage_id: string
  gpu?: number
  value: number
  max: number
  percent: number
}

export const DEFAULT_STAGES_META: StageMeta[] = [
  { id: '01_concept', num: '01', name: 'Concept Art', tool: 'Qwen Image 2.1', kind: 'image' },
  { id: '02_turnaround', num: '02', name: 'Turnaround Views', tool: 'Qwen Edit 2511 + Angles LoRA', kind: 'image' },
  { id: '03_vecshape', num: '03', name: 'Coarse 3D Mesh', tool: 'VecShape INT8', kind: 'mesh' },
  { id: '04_direct3d_v3', num: '04', name: 'High-Poly Refine', tool: 'Direct3D-V3 1536', kind: 'mesh' },
  { id: '05_cleanup', num: '05', name: 'Watertight Cleanup', tool: 'WTiVo + LODTailor', kind: 'mesh' },
  { id: '05b_retopo', num: '05b', name: 'Character Retopo', tool: 'Face-Priority Retopo / LATO.2', kind: 'mesh' },
  { id: '06_texture', num: '06', name: 'PBR Texturing', tool: 'UltraTex + FLUX.2 Klein 9B', kind: 'mesh' },
  { id: '07_rig', num: '07', name: 'Auto-Rig & Skin', tool: 'SkinTokens INT8', kind: 'mesh' },
  { id: '08_anim', num: '08', name: 'Text-to-Motion', tool: 'HY-Motion 1.0', kind: 'anim' },
  { id: '09_export', num: '09', name: 'Game Export', tool: 'Blender 4.2 -> GLB / FBX', kind: 'mesh' },
]

export const MOTION_PRESETS: Record<'civilian' | 'rts' | 'combat', MotionItem[]> = {
  civilian: [
    { name: 'idle', prompt: 'A young woman stands in a relaxed breathing idle stance, gently shifting weight and looking around naturally.', duration: 4.0 },
    { name: 'walk', prompt: 'A woman walks forward smoothly at a natural everyday pace with gentle relaxed arm swing.', duration: 3.0 },
    { name: 'run', prompt: 'A woman jogs forward briskly with balanced energetic stride and bent elbows.', duration: 2.5 },
    { name: 'work', prompt: 'A village worker leans slightly forward and performs steady rhythmic chores with both hands.', duration: 3.5 },
    { name: 'talk', prompt: 'A friendly person stands in place talking animatedly, gesturing expressively with both hands and nodding.', duration: 4.0 },
  ],
  rts: [
    { name: 'idle', prompt: 'A character stands in a relaxed breathing idle stance, gently shifting weight and looking around.', duration: 4.0 },
    { name: 'walk', prompt: 'A character walks forward steadily at a natural pace with balanced arm swing.', duration: 3.0 },
    { name: 'run', prompt: 'A character runs forward briskly with energetic arm and leg movement.', duration: 2.5 },
    { name: 'work', prompt: 'A character leans slightly forward and performs rhythmic manual work with both hands.', duration: 3.5 },
    { name: 'death', prompt: 'A character staggers backward, loses balance, and falls down onto the ground.', duration: 3.0 },
  ],
  combat: [
    { name: 'combat_idle', prompt: 'A warrior stands in an alert combat-ready idle stance, knees slightly bent and torso angled.', duration: 3.5 },
    { name: 'march', prompt: 'A soldier marches forward with firm confident steps and disciplined upright posture.', duration: 3.0 },
    { name: 'attack', prompt: 'A warrior steps forward and swings a weapon forcefully in a wide diagonal strike, then recovers.', duration: 2.5 },
    { name: 'hit_react', prompt: 'A warrior recoils backward from a sudden impact to the chest and quickly regains footing.', duration: 2.0 },
    { name: 'death', prompt: 'A warrior collapses to one knee and falls backward onto the ground.', duration: 3.0 },
  ],
}
