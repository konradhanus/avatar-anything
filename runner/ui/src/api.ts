import type { D3dQuality, MotionItem, PoseMode, ProjectFolder, RetopoMode, RunState, StatusResponse } from './types'

async function reqJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error((data && (data.error || data.message)) || `HTTP ${res.status}`)
  }
  return data as T
}

export const api = {
  status: () => reqJson<StatusResponse>('/api/status'),
  listRuns: () =>
    reqJson<{
      runs: RunState[]
      folders?: ProjectFolder[]
      folder_assignments?: Record<string, string>
      active_run_id: string | null
      active_run_ids?: string[]
    }>('/api/runs'),
  listFolders: () => reqJson<{ folders: ProjectFolder[]; assignments: Record<string, string> }>('/api/folders'),
  createFolder: (name: string) =>
    reqJson<{ status: string; folder: ProjectFolder; folders: ProjectFolder[]; assignments: Record<string, string> }>('/api/folders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    }),
  renameFolder: (folderId: string, name: string) =>
    reqJson<{ status: string; folder: ProjectFolder; folders: ProjectFolder[]; assignments: Record<string, string> }>(
      `/api/folders/${encodeURIComponent(folderId)}`,
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name }),
      },
    ),
  deleteFolder: (folderId: string) =>
    reqJson<{ status: string; deleted_id: string; unassigned_count: number; folders: ProjectFolder[]; assignments: Record<string, string> }>(
      `/api/folders/${encodeURIComponent(folderId)}`,
      { method: 'DELETE' },
    ),
  moveRunToFolder: (runId: string, folderId: string | null) =>
    reqJson<{ status: string; run_id: string; folder_id: string | null; folders: ProjectFolder[]; assignments: Record<string, string> }>(
      `/api/runs/${encodeURIComponent(runId)}/folder`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ folder_id: folderId }),
      },
    ),
  getRun: (runId: string) => reqJson<RunState>(`/api/runs/${encodeURIComponent(runId)}`),
  startComfy: (gpu: 'all' | 0 | 1 = 'all') =>
    reqJson<Record<string, unknown>>('/api/comfy/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ gpu }),
    }),
  startBlender: () => reqJson<Record<string, unknown>>('/api/blender/start', { method: 'POST' }),
  createRun: (payload: {
    name: string
    prompt: string
    pose_mode: PoseMode
    d3d_quality: D3dQuality
    anim_prompt: string
    anim_motions: MotionItem[]
    vert_num: number
    retopo_mode: RetopoMode
    seed: number
    step_by_step: boolean
    stages: string[]
  }) =>
    reqJson<RunState>('/api/runs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  approveRun: (runId: string, payload: { stage_id?: string | null; step_by_step: boolean; d3d_quality: D3dQuality; anim_motions: MotionItem[] }) =>
    reqJson<Record<string, unknown>>(`/api/runs/${encodeURIComponent(runId)}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  setMode: (runId: string, stepByStep: boolean) =>
    reqJson<Record<string, unknown>>(`/api/runs/${encodeURIComponent(runId)}/mode`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ step_by_step: stepByStep }),
    }),
  rerunStage: (
    runId: string,
    stageId: string,
    payload: {
      cascade: boolean
      prompt: string
      pose_mode: PoseMode
      d3d_quality: D3dQuality
      anim_prompt: string
      anim_motions: MotionItem[]
      vert_num: number
      retopo_mode: RetopoMode
      seed: number
      step_by_step: boolean
    },
  ) =>
    reqJson<Record<string, unknown>>(`/api/runs/${encodeURIComponent(runId)}/stages/${encodeURIComponent(stageId)}/run`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  blenderSend: (runId: string, stageId: string, relPath: string | null) =>
    reqJson<{ mode: string; filename: string; status: string }>(`/api/runs/${encodeURIComponent(runId)}/stages/${encodeURIComponent(stageId)}/blender-send`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rel_path: relPath }),
    }),
  blenderPull: (runId: string, stageId: string) =>
    reqJson<{ artifact: { filename: string }; status: string }>(`/api/runs/${encodeURIComponent(runId)}/stages/${encodeURIComponent(stageId)}/blender-pull`, {
      method: 'POST',
    }),
  retargetPreview: (runId: string, fbxRelPath: string, clipName?: string) =>
    reqJson<{ status: string; url: string; clip_name: string; source: 'export' | 'cache' | 'live_retarget'; size_kb: number }>(
      `/api/runs/${encodeURIComponent(runId)}/retarget-preview`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fbx_rel_path: fbxRelPath, clip_name: clipName }),
      },
    ),
  cancelRun: (runId?: string | null) =>
    reqJson<Record<string, unknown>>('/api/cancel', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_id: runId || null }),
    }),
  queueStatus: () => reqJson<Record<string, unknown>>('/api/queue'),
  queuePause: () => reqJson<Record<string, unknown>>('/api/queue/pause', { method: 'POST' }),
  queueResume: () => reqJson<Record<string, unknown>>('/api/queue/resume', { method: 'POST' }),
  queueClear: () => reqJson<Record<string, unknown>>('/api/queue/clear', { method: 'POST' }),
}
