import { useEffect, useMemo, useRef, useState, type DragEvent } from 'react'
import {
  Check,
  ChevronDown,
  ChevronRight,
  Folder,
  FolderOpen,
  FolderOutput,
  FolderPlus,
  GripVertical,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from 'lucide-react'
import { GlassButton, GlassCard } from './liquid-glass'
import type { GlassOptics } from './liquid-glass/glass-layer'
import { useI18n } from '../i18n/translations'
import type { ProjectFolder, RunState } from '../types'

const COLLAPSED_STORAGE_KEY = 'lg_studio_collapsed_folders'
const ROOT_DROP_ID = '__root__'

export interface ProjectsSidebarProps {
  runs: RunState[]
  folders: ProjectFolder[]
  folderAssignments: Record<string, string>
  currentRunId: string | null
  gpuSlots: Record<string, number>
  optics: GlassOptics
  statusLabel: (status?: string) => string
  badgeToneClass: (status?: string) => string
  formatRunDate: (ts?: number) => string
  formatPoseBadge: (poseMode?: string | null) => string
  onOpenRun: (runId: string) => void
  onRefresh: () => void
  onNewProject: () => void
  onCloneRun: (run: RunState) => void
  onCreateFolder: (name: string) => Promise<ProjectFolder | null>
  onRenameFolder: (folderId: string, name: string) => Promise<void>
  onDeleteFolder: (folderId: string) => Promise<void>
  onMoveRunToFolder: (runId: string, folderId: string | null) => Promise<void>
}

export function ProjectsSidebar({
  runs,
  folders,
  folderAssignments,
  currentRunId,
  gpuSlots,
  optics,
  statusLabel,
  badgeToneClass,
  formatRunDate,
  formatPoseBadge,
  onOpenRun,
  onRefresh,
  onNewProject,
  onCloneRun,
  onCreateFolder,
  onRenameFolder,
  onDeleteFolder,
  onMoveRunToFolder,
}: ProjectsSidebarProps) {
  const { t, fmt } = useI18n()

  const [collapsedFolders, setCollapsedFolders] = useState<Set<string>>(() => {
    try {
      const raw = localStorage.getItem(COLLAPSED_STORAGE_KEY)
      const parsed = raw ? JSON.parse(raw) : []
      return new Set(Array.isArray(parsed) ? parsed.filter((x) => typeof x === 'string') : [])
    } catch {
      return new Set()
    }
  })

  const [creatingFolder, setCreatingFolder] = useState(false)
  const [newFolderName, setNewFolderName] = useState('')
  const [submittingFolder, setSubmittingFolder] = useState(false)

  const [editingFolderId, setEditingFolderId] = useState<string | null>(null)
  const [editingFolderName, setEditingFolderName] = useState('')

  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)

  const [draggingRunId, setDraggingRunId] = useState<string | null>(null)
  const [dragOverTarget, setDragOverTarget] = useState<string | null>(null)
  const [isScrolled, setIsScrolled] = useState(false)

  const scrollContainerRef = useRef<HTMLDivElement>(null)
  const createInputRef = useRef<HTMLInputElement>(null)
  const renameInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    try {
      localStorage.setItem(COLLAPSED_STORAGE_KEY, JSON.stringify([...collapsedFolders]))
    } catch {
      // ignore storage errors
    }
  }, [collapsedFolders])

  useEffect(() => {
    if (creatingFolder) {
      const id = requestAnimationFrame(() => createInputRef.current?.focus())
      return () => cancelAnimationFrame(id)
    }
  }, [creatingFolder])

  useEffect(() => {
    if (editingFolderId) {
      const id = requestAnimationFrame(() => {
        renameInputRef.current?.focus()
        renameInputRef.current?.select()
      })
      return () => cancelAnimationFrame(id)
    }
  }, [editingFolderId])

  // Nudge Liquid Glass WebGL2 geometry measurement when folder tree height changes
  useEffect(() => {
    const id = requestAnimationFrame(() => {
      document.querySelectorAll('[data-glass-host]').forEach((el) => el.dispatchEvent(new Event('glass-measure')))
    })
    return () => cancelAnimationFrame(id)
  }, [folders.length, collapsedFolders.size, creatingFolder, confirmDeleteId, editingFolderId])

  const validFolderIds = useMemo(() => new Set(folders.map((f) => f.id)), [folders])

  const { runsByFolder, unfiledRuns } = useMemo(() => {
    const map: Record<string, RunState[]> = {}
    for (const f of folders) map[f.id] = []
    const unfiled: RunState[] = []
    for (const r of runs) {
      const assigned = folderAssignments[r.id]
      if (assigned && validFolderIds.has(assigned)) {
        map[assigned].push(r)
      } else {
        unfiled.push(r)
      }
    }
    return { runsByFolder: map, unfiledRuns: unfiled }
  }, [runs, folders, folderAssignments, validFolderIds])

  const toggleCollapse = (folderId: string) => {
    setCollapsedFolders((prev) => {
      const next = new Set(prev)
      if (next.has(folderId)) next.delete(folderId)
      else next.add(folderId)
      return next
    })
  }

  const expandFolder = (folderId: string) => {
    setCollapsedFolders((prev) => {
      if (!prev.has(folderId)) return prev
      const next = new Set(prev)
      next.delete(folderId)
      return next
    })
  }

  const submitCreateFolder = async () => {
    const clean = newFolderName.trim()
    if (!clean || submittingFolder) return
    setSubmittingFolder(true)
    try {
      const created = await onCreateFolder(clean)
      if (created) {
        expandFolder(created.id)
        setNewFolderName('')
        setCreatingFolder(false)
      }
    } finally {
      setSubmittingFolder(false)
    }
  }

  const startRename = (folder: ProjectFolder) => {
    setConfirmDeleteId(null)
    setCreatingFolder(false)
    setEditingFolderId(folder.id)
    setEditingFolderName(folder.name)
  }

  const submitRename = async (folder: ProjectFolder) => {
    const clean = editingFolderName.trim()
    if (!clean) return
    if (clean === folder.name) {
      setEditingFolderId(null)
      return
    }
    setSubmittingFolder(true)
    try {
      await onRenameFolder(folder.id, clean)
      setEditingFolderId(null)
    } finally {
      setSubmittingFolder(false)
    }
  }

  const confirmDelete = async (folderId: string) => {
    if (submittingFolder) return
    setSubmittingFolder(true)
    try {
      await onDeleteFolder(folderId)
      setConfirmDeleteId(null)
      setCollapsedFolders((prev) => {
        if (!prev.has(folderId)) return prev
        const next = new Set(prev)
        next.delete(folderId)
        return next
      })
    } finally {
      setSubmittingFolder(false)
    }
  }

  const extractDraggedRunId = (e: DragEvent): string | null => {
    return (
      e.dataTransfer.getData('application/x-avatar-run-id') ||
      e.dataTransfer.getData('text/plain') ||
      draggingRunId ||
      null
    )
  }

  const handleContainerDragOver = (e: DragEvent<HTMLDivElement>) => {
    const el = scrollContainerRef.current
    if (!el || !draggingRunId) return
    const rect = el.getBoundingClientRect()
    const edge = 52
    if (e.clientY - rect.top < edge) {
      el.scrollTop -= 12
    } else if (rect.bottom - e.clientY < edge) {
      el.scrollTop += 12
    }
  }

  const handleDropOnFolder = async (e: DragEvent, folderId: string) => {
    e.preventDefault()
    e.stopPropagation()
    const runId = extractDraggedRunId(e)
    setDragOverTarget(null)
    setDraggingRunId(null)
    if (!runId) return
    expandFolder(folderId)
    await onMoveRunToFolder(runId, folderId)
  }

  const handleDropOnRoot = async (e: DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    const runId = extractDraggedRunId(e)
    setDragOverTarget(null)
    setDraggingRunId(null)
    if (!runId) return
    await onMoveRunToFolder(runId, null)
  }

  const draggedRunFolderId = draggingRunId ? folderAssignments[draggingRunId] || null : null

  const renderProjectCard = (r: RunState, insideFolder: boolean) => {
    const isActive = currentRunId === r.id
    const isDragging = draggingRunId === r.id
    const thumb = r.stages?.['01_concept']?.artifacts?.find((a) => a.type === 'image')
    const stVals = Object.values(r.stages || {})
    const doneCnt = stVals.filter((s) => s.status === 'done' || s.status === 'waiting_approval').length
    const gpuSlot = gpuSlots[r.id]

    return (
      <li
        key={r.id}
        draggable
        onDragStart={(e) => {
          e.stopPropagation()
          e.dataTransfer.setData('application/x-avatar-run-id', r.id)
          e.dataTransfer.setData('text/plain', r.id)
          e.dataTransfer.effectAllowed = 'move'
          setDraggingRunId(r.id)
        }}
        onDragEnd={() => {
          setDraggingRunId(null)
          setDragOverTarget(null)
        }}
        onClick={() => onOpenRun(r.id)}
        className={`group cursor-pointer rounded-2xl border p-2.5 transition-all select-none ${
          isDragging
            ? 'scale-[0.98] border-sky-400/70 bg-sky-500/15 opacity-45 ring-1 ring-sky-400/50'
            : isActive
              ? 'border-sky-500/70 bg-sky-500/12 shadow-sm dark:border-sky-400/60 dark:bg-sky-500/18'
              : 'border-black/8 bg-white/35 hover:border-black/20 hover:bg-white/55 dark:border-white/10 dark:bg-white/5 dark:hover:border-white/22 dark:hover:bg-white/10'
        }`}
      >
        <div className="flex items-start gap-2">
          <div className="flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-black/10 bg-black/40 font-mono-code text-xs font-bold text-amber-400 dark:border-white/12">
            {thumb ? (
              <img
                src={thumb.url}
                alt={r.name}
                loading="lazy"
                draggable={false}
                className="pointer-events-none size-full object-cover"
              />
            ) : (
              (r.name || '3D').slice(0, 2).toUpperCase()
            )}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-start justify-between gap-1">
              <div className="truncate text-[13px] font-semibold" title={r.name}>
                {r.name || r.id}
              </div>
              <span
                title={t.dragToMoveHint}
                className="mt-0.5 shrink-0 cursor-grab opacity-30 transition group-hover:opacity-75 active:cursor-grabbing"
              >
                <GripVertical className="size-3.5" />
              </span>
            </div>
            <div className="truncate text-[11px] opacity-60" title={r.prompt}>
              {r.prompt}
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-1 font-mono-code text-[10px]">
              <span className="rounded-full border border-emerald-500/35 bg-emerald-500/12 px-1.5 py-0.5 text-emerald-600 dark:text-emerald-300">
                {formatPoseBadge(r.pose_mode)}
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

        <div className="mt-2 flex items-center justify-between gap-1.5">
          <span className={`lg-pill h-5! px-2! text-[10.5px]! ${badgeToneClass(r.status)}`}>
            {statusLabel(r.status)}
          </span>
          <div className="flex items-center gap-1">
            {insideFolder && (
              <button
                type="button"
                title={t.folderRemoveFromFolder}
                aria-label={t.folderRemoveFromFolder}
                onClick={(ev) => {
                  ev.stopPropagation()
                  onMoveRunToFolder(r.id, null)
                }}
                className="flex size-5 cursor-pointer items-center justify-center rounded-full border border-black/12 bg-white/50 opacity-75 transition hover:border-amber-500/50 hover:bg-amber-500/15 hover:text-amber-600 hover:opacity-100 dark:border-white/14 dark:bg-white/10 dark:hover:text-amber-300"
              >
                <FolderOutput className="size-3" />
              </button>
            )}
            <button
              type="button"
              onClick={(ev) => {
                ev.stopPropagation()
                onCloneRun(r)
              }}
              className="cursor-pointer rounded-full border border-black/12 bg-white/50 px-2.5 py-0.5 text-[11px] font-medium transition hover:bg-white/80 dark:border-white/14 dark:bg-white/10 dark:hover:bg-white/20"
            >
              {t.cloneToTpose}
            </button>
          </div>
        </div>
      </li>
    )
  }

  return (
    <GlassCard tint={0.58} blur={12} optics={optics} className="rounded-[26px]! p-3">
      {/* Header */}
      <div className="mb-2.5 flex items-center justify-between gap-2 px-1">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-bold">{t.projectsTitle}</h2>
          <span className="lg-pill h-6! px-2! text-[11px]!">{runs.length}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <GlassButton
            size="sm"
            pull={false}
            aria-label={t.newFolderBtn}
            title={t.newFolderBtn}
            icon={<FolderPlus />}
            onClick={() => {
              setEditingFolderId(null)
              setConfirmDeleteId(null)
              setCreatingFolder((prev) => !prev)
            }}
          />
          <GlassButton
            size="sm"
            pull={false}
            aria-label={t.refreshProjects}
            icon={<RefreshCw />}
            onClick={onRefresh}
          />
        </div>
      </div>

      {/* Primary Action Buttons */}
      <div className="mb-2.5 flex flex-col gap-1.5">
        <GlassButton
          size="sm"
          pull={false}
          material="tinted"
          className="w-full justify-center bg-[#0088ff] text-white"
          icon={<Plus />}
          onClick={onNewProject}
        >
          {t.newProjectBtn}
        </GlassButton>
        <GlassButton
          size="sm"
          pull={false}
          className="w-full justify-center"
          icon={<FolderPlus />}
          onClick={() => {
            setEditingFolderId(null)
            setConfirmDeleteId(null)
            setCreatingFolder(true)
          }}
        >
          {t.newFolderBtn}
        </GlassButton>
      </div>

      {/* Inline Create Folder Box */}
      {creatingFolder && (
        <div className="mb-2.5 rounded-2xl border border-sky-400/45 bg-sky-500/10 p-2">
          <form
            onSubmit={(e) => {
              e.preventDefault()
              submitCreateFolder()
            }}
            className="flex items-center gap-1.5"
          >
            <Folder className="size-4 shrink-0 text-amber-500 dark:text-amber-400" />
            <input
              ref={createInputRef}
              type="text"
              value={newFolderName}
              maxLength={64}
              onChange={(e) => setNewFolderName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Escape') {
                  setCreatingFolder(false)
                  setNewFolderName('')
                }
              }}
              placeholder={t.folderNamePlaceholder}
              className="lg-well min-w-0 flex-1 rounded-xl px-2.5 py-1 text-xs outline-none"
            />
            <button
              type="submit"
              disabled={!newFolderName.trim() || submittingFolder}
              title={t.folderCreateConfirm}
              aria-label={t.folderCreateConfirm}
              className="flex size-7 shrink-0 cursor-pointer items-center justify-center rounded-xl bg-sky-500 text-white transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Check className="size-3.5" />
            </button>
            <button
              type="button"
              title={t.folderCancel}
              aria-label={t.folderCancel}
              onClick={() => {
                setCreatingFolder(false)
                setNewFolderName('')
              }}
              className="flex size-7 shrink-0 cursor-pointer items-center justify-center rounded-xl border border-black/12 bg-white/40 transition hover:bg-white/70 dark:border-white/14 dark:bg-white/10 dark:hover:bg-white/20"
            >
              <X className="size-3.5" />
            </button>
          </form>
        </div>
      )}

      {/* Scrollable Folders & Projects Tree + Floating Quick-Drop Dock when scrolled */}
      <div className="relative">
        {draggingRunId && folders.length > 0 && isScrolled && (
          <div className="absolute inset-x-0 top-0 z-20 rounded-2xl border border-sky-400/55 bg-white/92 p-2 shadow-xl backdrop-blur-md dark:bg-slate-900/92">
            <div className="mb-1.5 text-[10.5px] font-semibold tracking-wide text-sky-700 uppercase dark:text-sky-300">
              {t.folderQuickDropTitle}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {folders.map((folder) => {
                const isOver = dragOverTarget === `dock:${folder.id}`
                const isSame = draggedRunFolderId === folder.id
                return (
                  <div
                    key={folder.id}
                    onDragOver={(e) => {
                      e.preventDefault()
                      e.stopPropagation()
                      e.dataTransfer.dropEffect = 'move'
                      if (dragOverTarget !== `dock:${folder.id}`) setDragOverTarget(`dock:${folder.id}`)
                    }}
                    onDragLeave={(e) => {
                      if (!e.currentTarget.contains(e.relatedTarget as Node)) {
                        setDragOverTarget((cur) => (cur === `dock:${folder.id}` ? null : cur))
                      }
                    }}
                    onDrop={(e) => handleDropOnFolder(e, folder.id)}
                    className={`inline-flex max-w-full items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition ${
                      isOver
                        ? 'scale-105 border-sky-400 bg-sky-500 text-white shadow-sm'
                        : isSame
                          ? 'border-black/10 bg-black/5 opacity-45 dark:border-white/10 dark:bg-white/5'
                          : 'border-sky-400/35 bg-sky-500/10 text-sky-800 dark:text-sky-200'
                    }`}
                  >
                    <Folder className="size-3 shrink-0" />
                    <span className="truncate">{folder.name}</span>
                  </div>
                )
              })}
              {draggedRunFolderId && (
                <div
                  onDragOver={(e) => {
                    e.preventDefault()
                    e.stopPropagation()
                    e.dataTransfer.dropEffect = 'move'
                    if (dragOverTarget !== `dock:${ROOT_DROP_ID}`) setDragOverTarget(`dock:${ROOT_DROP_ID}`)
                  }}
                  onDragLeave={(e) => {
                    if (!e.currentTarget.contains(e.relatedTarget as Node)) {
                      setDragOverTarget((cur) => (cur === `dock:${ROOT_DROP_ID}` ? null : cur))
                    }
                  }}
                  onDrop={handleDropOnRoot}
                  className={`inline-flex items-center gap-1 rounded-full border border-dashed px-2.5 py-1 text-[11px] font-semibold transition ${
                    dragOverTarget === `dock:${ROOT_DROP_ID}`
                      ? 'scale-105 border-amber-400 bg-amber-500 text-white'
                      : 'border-amber-500/45 bg-amber-500/12 text-amber-700 dark:text-amber-300'
                  }`}
                >
                  <FolderOutput className="size-3 shrink-0" />
                  <span>{t.folderUnfiledTitle}</span>
                </div>
              )}
            </div>
          </div>
        )}

        <div
          ref={scrollContainerRef}
          onScroll={(e) => setIsScrolled(e.currentTarget.scrollTop > 36)}
          onDragOver={handleContainerDragOver}
          className="flex max-h-[700px] flex-col gap-2.5 overflow-y-auto pr-0.5"
        >
          {/* Folders Section */}
          {folders.length > 0 && (
            <div className="flex flex-col gap-2">
              {folders.map((folder) => {
                const folderRuns = runsByFolder[folder.id] || []
                const isCollapsed = collapsedFolders.has(folder.id)
                const isEditing = editingFolderId === folder.id
                const isConfirmingDelete = confirmDeleteId === folder.id
                const isDropTarget = dragOverTarget === folder.id

                return (
                  <div
                    key={folder.id}
                    onDragOver={(e) => {
                      e.preventDefault()
                      e.dataTransfer.dropEffect = 'move'
                      if (dragOverTarget !== folder.id) setDragOverTarget(folder.id)
                    }}
                    onDragLeave={(e) => {
                      if (!e.currentTarget.contains(e.relatedTarget as Node)) {
                        setDragOverTarget((cur) => (cur === folder.id ? null : cur))
                      }
                    }}
                    onDrop={(e) => handleDropOnFolder(e, folder.id)}
                    className={`rounded-2xl border transition-all ${
                      isDropTarget
                        ? 'border-sky-400 bg-sky-500/18 shadow-md ring-2 ring-sky-400/45'
                        : draggingRunId && draggedRunFolderId !== folder.id
                          ? 'border-dashed border-sky-400/45 bg-white/30 dark:border-sky-400/40 dark:bg-white/[0.05]'
                          : 'border-black/10 bg-white/28 dark:border-white/12 dark:bg-white/[0.04]'
                    }`}
                  >
                    {/* Folder Header */}
                    <div
                      onClick={() => {
                        if (!isEditing) toggleCollapse(folder.id)
                      }}
                      className="flex cursor-pointer items-center gap-1.5 px-2.5 py-2"
                    >
                      <span className="shrink-0 opacity-65">
                        {isCollapsed ? <ChevronRight className="size-3.5" /> : <ChevronDown className="size-3.5" />}
                      </span>
                      {isDropTarget || !isCollapsed ? (
                        <FolderOpen
                          className={`size-4 shrink-0 ${
                            isDropTarget ? 'text-sky-500 dark:text-sky-300' : 'text-amber-500 dark:text-amber-400'
                          }`}
                        />
                      ) : (
                        <Folder className="size-4 shrink-0 text-amber-500 dark:text-amber-400" />
                      )}

                      {isEditing ? (
                        <form
                          onClick={(e) => e.stopPropagation()}
                          onSubmit={(e) => {
                            e.preventDefault()
                            submitRename(folder)
                          }}
                          className="flex min-w-0 flex-1 items-center gap-1"
                        >
                          <input
                            ref={renameInputRef}
                            type="text"
                            value={editingFolderName}
                            maxLength={64}
                            onChange={(e) => setEditingFolderName(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === 'Escape') {
                                setEditingFolderId(null)
                              }
                            }}
                            className="lg-well min-w-0 flex-1 rounded-lg px-2 py-0.5 text-xs font-semibold outline-none"
                          />
                          <button
                            type="submit"
                            disabled={!editingFolderName.trim() || submittingFolder}
                            title={t.folderSave}
                            aria-label={t.folderSave}
                            className="flex size-6 shrink-0 cursor-pointer items-center justify-center rounded-lg bg-emerald-500 text-white transition hover:bg-emerald-400 disabled:opacity-40"
                          >
                            <Check className="size-3" />
                          </button>
                          <button
                            type="button"
                            title={t.folderCancel}
                            aria-label={t.folderCancel}
                            onClick={() => setEditingFolderId(null)}
                            className="flex size-6 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-black/12 bg-white/40 transition hover:bg-white/70 dark:border-white/14 dark:bg-white/10"
                          >
                            <X className="size-3" />
                          </button>
                        </form>
                      ) : (
                        <>
                          <span
                            onDoubleClick={(e) => {
                              e.stopPropagation()
                              startRename(folder)
                            }}
                            title={folder.name}
                            className="min-w-0 flex-1 truncate text-[12.5px] font-bold"
                          >
                            {folder.name}
                          </span>
                          <span className="lg-pill h-5! shrink-0 px-1.5! text-[10px]!">{folderRuns.length}</span>
                          <div
                            className="flex shrink-0 items-center gap-0.5"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <button
                              type="button"
                              title={t.folderRenameTitle}
                              aria-label={t.folderRenameTitle}
                              onClick={() => startRename(folder)}
                              className="flex size-6 cursor-pointer items-center justify-center rounded-lg opacity-55 transition hover:bg-black/8 hover:opacity-100 dark:hover:bg-white/12"
                            >
                              <Pencil className="size-3" />
                            </button>
                            <button
                              type="button"
                              title={t.folderDeleteTitle}
                              aria-label={t.folderDeleteTitle}
                              onClick={() => {
                                setEditingFolderId(null)
                                setConfirmDeleteId((cur) => (cur === folder.id ? null : folder.id))
                              }}
                              className="flex size-6 cursor-pointer items-center justify-center rounded-lg opacity-55 transition hover:bg-red-500/18 hover:text-red-500 hover:opacity-100"
                            >
                              <Trash2 className="size-3" />
                            </button>
                          </div>
                        </>
                      )}
                    </div>

                    {/* Inline Safe Delete Confirmation */}
                    {isConfirmingDelete && (
                      <div
                        onClick={(e) => e.stopPropagation()}
                        className="mx-2 mb-2 flex flex-col gap-1.5 rounded-xl border border-red-500/40 bg-red-500/10 p-2 text-[11px]"
                      >
                        <div className="font-medium leading-snug text-red-700 dark:text-red-300">
                          {fmt(t.folderDeleteConfirm, { name: folder.name })}
                        </div>
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteId(null)}
                            className="cursor-pointer rounded-lg border border-black/12 bg-white/60 px-2 py-0.5 text-[11px] font-medium transition hover:bg-white dark:border-white/14 dark:bg-white/10 dark:hover:bg-white/20"
                          >
                            {t.folderCancel}
                          </button>
                          <button
                            type="button"
                            disabled={submittingFolder}
                            onClick={() => confirmDelete(folder.id)}
                            className="cursor-pointer rounded-lg bg-red-500 px-2.5 py-0.5 text-[11px] font-semibold text-white transition hover:bg-red-400 disabled:opacity-50"
                          >
                            {t.folderDeleteYes}
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Active Drop Cue */}
                    {isDropTarget && (
                      <div className="mx-2 mb-2 rounded-xl border border-dashed border-sky-400/75 bg-sky-500/15 px-2.5 py-1.5 text-center text-[11px] font-semibold text-sky-700 dark:text-sky-200">
                        {fmt(t.folderDropHere, { name: folder.name })}
                      </div>
                    )}

                    {/* Folder Contents */}
                    {!isCollapsed && (
                      <div className="px-1.5 pb-1.5">
                        {folderRuns.length === 0 ? (
                          <div className="rounded-xl border border-dashed border-black/12 px-2.5 py-3 text-center text-[11px] opacity-55 dark:border-white/14">
                            {t.folderEmptyDrop}
                          </div>
                        ) : (
                          <ul className="flex flex-col gap-1.5">
                            {folderRuns.map((r) => renderProjectCard(r, true))}
                          </ul>
                        )}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}

          {/* Unfiled / Root Projects Section (also a drop target to take runs out of folders) */}
          <div
            onDragOver={(e) => {
              if (!draggedRunFolderId) return
              e.preventDefault()
              e.dataTransfer.dropEffect = 'move'
              if (dragOverTarget !== ROOT_DROP_ID) setDragOverTarget(ROOT_DROP_ID)
            }}
            onDragLeave={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget as Node)) {
                setDragOverTarget((cur) => (cur === ROOT_DROP_ID ? null : cur))
              }
            }}
            onDrop={(e) => {
              if (!draggedRunFolderId) return
              handleDropOnRoot(e)
            }}
            className={`rounded-2xl transition-all ${
              dragOverTarget === ROOT_DROP_ID
                ? 'border border-amber-400 bg-amber-500/14 p-1.5 ring-2 ring-amber-400/45'
                : draggedRunFolderId
                  ? 'border border-dashed border-amber-400/45 bg-amber-500/[0.05] p-1.5'
                  : ''
            }`}
          >
            {folders.length > 0 && (
              <div className="mb-1.5 flex items-center justify-between gap-2 px-1">
                <span className="text-[11px] font-semibold tracking-wide uppercase opacity-60">
                  {t.folderUnfiledTitle}
                </span>
                <span className="lg-pill h-5! px-1.5! text-[10px]!">{unfiledRuns.length}</span>
              </div>
            )}

            {draggedRunFolderId && (
              <div className="mb-2 rounded-xl border border-dashed border-amber-500/50 bg-amber-500/10 px-2.5 py-1.5 text-center text-[11px] font-medium text-amber-700 dark:text-amber-300">
                {t.folderDropUnfiled}
              </div>
            )}

            <ul className="flex flex-col gap-2">
              {runs.length === 0 && (
                <li className="rounded-2xl border border-dashed border-black/15 p-4 text-center text-xs opacity-65 dark:border-white/15">
                  {t.noProjects}
                </li>
              )}
              {unfiledRuns.map((r) => renderProjectCard(r, false))}
            </ul>
          </div>
        </div>
      </div>
    </GlassCard>
  )
}
