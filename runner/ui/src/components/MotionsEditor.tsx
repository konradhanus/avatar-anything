import { useState } from 'react'
import { ChevronDown, ChevronUp, Copy, Film, Play, Plus, Repeat, Smile, Swords, Trash2, Users } from 'lucide-react'
import { GlassButton, GlassButtonGroup, GlassButtonGroupItem, GlassButtonGroupSeparator } from './liquid-glass'
import { MOTION_PRESETS, type MotionItem } from '../types'

const LOOP_KEYS = ['idle', 'walk', 'march', 'run', 'jog', 'sprint', 'work', 'breathe', 'patrol', 'carry', 'talk', 'dance', 'stand', 'loop']
const ONESHOT_KEYS = ['death', 'die', 'fall', 'collapse', 'hit', 'react', 'attack', 'strike', 'slash', 'jump', 'dodge']

function isCyclicMotion(name: string) {
  const low = (name || '').toLowerCase()
  if (ONESHOT_KEYS.some((k) => low.includes(k))) return false
  return LOOP_KEYS.some((k) => low.includes(k))
}

interface MotionsEditorProps {
  motions: MotionItem[]
  onChange: (next: MotionItem[]) => void
  canRunStage08: boolean
  onRunStage08: () => void
  hasExistingRun: boolean
}

function formatMotionCount(n: number) {
  if (n === 1) return '1 ruch'
  if (n >= 2 && n <= 4) return `${n} ruchy`
  return `${n} ruchow`
}

export function MotionsEditor({
  motions,
  onChange,
  canRunStage08,
  onRunStage08,
  hasExistingRun,
}: MotionsEditorProps) {
  const [expanded, setExpanded] = useState(true)

  const applyPreset = (key: 'civilian' | 'rts' | 'combat') => {
    const preset = MOTION_PRESETS[key]
    const existing = new Set(motions.map((m) => (m.name || '').trim().toLowerCase()))
    const onlyGeneric =
      motions.length === 1 &&
      (!motions[0].prompt.trim() || motions[0].name === 'walk' || motions[0].name === 'motion_01')
    if (onlyGeneric && !hasExistingRun) {
      onChange(preset.map((p) => ({ ...p })))
    } else {
      const merged = [...motions]
      for (const item of preset) {
        if (!existing.has(item.name.toLowerCase())) merged.push({ ...item })
      }
      onChange(merged)
    }
    setExpanded(true)
  }

  const updateRow = (idx: number, patch: Partial<MotionItem>) => {
    const copy = motions.map((m, i) => (i === idx ? { ...m, ...patch } : m))
    onChange(copy)
  }

  const addMotion = () => {
    onChange([...motions, { name: `motion_${String(motions.length + 1).padStart(2, '0')}`, prompt: '', duration: 3.0 }])
    setExpanded(true)
  }

  const duplicateMotion = (idx: number) => {
    const src = motions[idx]
    const copy = [...motions]
    copy.splice(idx + 1, 0, {
      name: `${src.name || 'motion'}_${motions.length + 1}`,
      prompt: src.prompt || '',
      duration: src.duration ?? 3.0,
    })
    onChange(copy)
  }

  const deleteMotion = (idx: number) => {
    if (motions.length <= 1) return
    onChange(motions.filter((_, i) => i !== idx))
  }

  return (
    <div className="border-t border-black/8 pt-3 dark:border-white/10">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="flex cursor-pointer items-center gap-2 text-left text-xs font-semibold opacity-85 transition-opacity hover:opacity-100"
        >
          <Film className="size-3.5 text-sky-500 dark:text-sky-400" />
          <span>Ruchy i animacje (HY-Motion · Dual-GPU etap 08)</span>
          <span className="lg-pill h-6! px-2.5! text-[11px]!">{formatMotionCount(motions.length)}</span>
          {expanded ? <ChevronUp className="size-3.5 opacity-60" /> : <ChevronDown className="size-3.5 opacity-60" />}
        </button>

        <div className="flex flex-wrap items-center gap-2">
          <GlassButtonGroup size="sm" material="clear" aria-label="Presety animacji">
            <GlassButtonGroupItem onClick={addMotion}>
              <Plus /> Dodaj ruch
            </GlassButtonGroupItem>
            <GlassButtonGroupSeparator />
            <GlassButtonGroupItem onClick={() => applyPreset('civilian')}>
              <Smile /> Cywil / NPC (5)
            </GlassButtonGroupItem>
            <GlassButtonGroupItem onClick={() => applyPreset('rts')}>
              <Users /> Pakiet RTS (5)
            </GlassButtonGroupItem>
            <GlassButtonGroupItem onClick={() => applyPreset('combat')}>
              <Swords /> Walka (5)
            </GlassButtonGroupItem>
          </GlassButtonGroup>

          <GlassButton
            size="sm"
            pull={false}
            material="tinted"
            className="bg-sky-500 text-white"
            disabled={!canRunStage08}
            icon={<Play />}
            onClick={onRunStage08}
          >
            Generuj ruchy (08)
          </GlassButton>
        </div>
      </div>

      {expanded && (
        <div className="mt-2.5 flex max-h-[196px] flex-col gap-1.5 overflow-y-auto pr-1">
          {motions.map((motion, idx) => (
            <div
              key={idx}
              className="grid grid-cols-[28px_124px_54px_minmax(0,1fr)_78px_auto] items-center gap-2"
            >
              <span className="font-mono-code text-center text-[11px] opacity-55">#{idx + 1}</span>
              <input
                type="text"
                value={motion.name}
                onChange={(e) => updateRow(idx, { name: e.target.value })}
                placeholder="np. walk"
                className="lg-well h-8 rounded-full px-3 text-xs outline-none"
              />
              <span
                title={isCyclicMotion(motion.name) ? 'Auto-petla (seamless loop blend w etapie 09)' : 'Jednorazowa animacja (one-shot)'}
                className={`inline-flex h-6 items-center justify-center gap-1 rounded-full border font-mono-code text-[10px] font-semibold ${
                  isCyclicMotion(motion.name)
                    ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                    : 'border-amber-500/35 bg-amber-500/12 text-amber-800 dark:text-amber-300'
                }`}
              >
                {isCyclicMotion(motion.name) ? (
                  <>
                    <Repeat className="size-2.5" /> loop
                  </>
                ) : (
                  '1x'
                )}
              </span>
              <input
                type="text"
                value={motion.prompt}
                onChange={(e) => updateRow(idx, { prompt: e.target.value })}
                placeholder="Opisz ruch po angielsku, np. A character walks forward calmly..."
                className="lg-well h-8 rounded-full px-3.5 text-xs outline-none"
              />
              <div className="relative flex items-center">
                <input
                  type="number"
                  min={1}
                  max={10}
                  step={0.5}
                  value={motion.duration}
                  onChange={(e) => {
                    const v = parseFloat(e.target.value)
                    if (!Number.isNaN(v)) updateRow(idx, { duration: Math.max(1, Math.min(10, v)) })
                  }}
                  className="lg-well h-8 w-full rounded-full pr-6 pl-3 font-mono-code text-xs outline-none"
                />
                <span className="pointer-events-none absolute right-2.5 font-mono-code text-[10px] opacity-55">s</span>
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  title="Duplikuj ten ruch"
                  onClick={() => duplicateMotion(idx)}
                  className="flex size-7 cursor-pointer items-center justify-center rounded-full border border-black/10 bg-white/40 opacity-75 transition hover:opacity-100 dark:border-white/12 dark:bg-white/8"
                >
                  <Copy className="size-3" />
                </button>
                <button
                  type="button"
                  title="Usun ten ruch"
                  disabled={motions.length <= 1}
                  onClick={() => deleteMotion(idx)}
                  className="flex size-7 cursor-pointer items-center justify-center rounded-full border border-red-500/30 bg-red-500/10 text-red-500 opacity-80 transition hover:opacity-100 disabled:cursor-not-allowed disabled:opacity-30 dark:text-red-400"
                >
                  <Trash2 className="size-3" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
