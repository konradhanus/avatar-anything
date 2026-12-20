import { useState } from 'react'
import { Check, Copy, Cpu, Sparkles } from 'lucide-react'
import {
  GlassDialog,
  GlassDialogClose,
  GlassDialogContent,
  GlassDialogDescription,
  GlassDialogFooter,
  GlassDialogTitle,
} from './liquid-glass/glass-dialog'
import { GlassButton } from './liquid-glass'
import { toast } from './liquid-glass/glass-toast'
import type { McpInfo } from '../types'

interface McpDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  mcpInfo: McpInfo | null
}

const MCP_TOOL_NAMES = [
  'pipeline_status',
  'pipeline_start_workers',
  'pipeline_list_runs',
  'pipeline_get_run',
  'pipeline_create_run',
  'pipeline_update_run',
  'pipeline_approve_next',
  'pipeline_rerun_stage',
  'pipeline_set_mode',
  'pipeline_cancel_run',
  'pipeline_watch_until_event',
  'pipeline_tail_logs',
  'pipeline_get_workflow',
  'pipeline_patch_workflow',
  'pipeline_blender_roundtrip',
  'pipeline_ui_focus',
]

export function McpDialog({ open, onOpenChange, mcpInfo }: McpDialogProps) {
  const [copiedWhich, setCopiedWhich] = useState<'http' | 'stdio' | null>(null)

  const httpUrl = mcpInfo?.http_url || `${window.location.origin}/mcp`
  const pyExe = mcpInfo?.stdio_python || 'python'
  const scriptPath = mcpInfo?.stdio_script || './mcp/pipeline_mcp_server.py'

  const httpJson = JSON.stringify({ mcpServers: { 'character-pipeline': { url: httpUrl } } }, null, 2)
  const stdioJson = JSON.stringify(
    { mcpServers: { 'character-pipeline': { command: pyExe, args: [scriptPath] } } },
    null,
    2,
  )

  const copySnippet = async (kind: 'http' | 'stdio', text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedWhich(kind)
      toast.success({
        title: 'Skopiowano konfiguracje MCP',
        description: kind === 'http' ? `Streamable HTTP (${httpUrl})` : 'Stdio MCP bridge (auto-start Studio)',
      })
      setTimeout(() => setCopiedWhich(null), 1800)
    } catch {
      window.prompt('Skopiuj konfiguracje MCP:', text)
    }
  }

  return (
    <GlassDialog open={open} onOpenChange={onOpenChange}>
      <GlassDialogContent className="w-[min(46rem,calc(100%-2rem))]! max-h-[88vh] overflow-y-auto">
        <div className="flex items-center gap-2.5">
          <div className="flex size-9 items-center justify-center rounded-2xl bg-sky-500/20 text-sky-400">
            <Sparkles className="size-5" />
          </div>
          <div>
            <GlassDialogTitle>Wspolpraca z dowolnym AI (MCP Server)</GlassDialogTitle>
            <GlassDialogDescription>
              Antigravity, Claude Desktop, Cursor, Windsurf lub dowolny agent wspoldzieli to samo okno, projekty i obie karty RTX 3090 na zywo.
            </GlassDialogDescription>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <div className="flex flex-col gap-2 rounded-2xl border border-black/10 bg-black/5 p-3 dark:border-white/12 dark:bg-white/6">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold">1. Streamable HTTP</span>
              <GlassButton
                size="sm"
                pull={false}
                material="tinted"
                className="bg-[#0088ff] text-white"
                icon={copiedWhich === 'http' ? <Check /> : <Copy />}
                onClick={() => copySnippet('http', httpJson)}
              >
                {copiedWhich === 'http' ? 'Skopiowano' : 'Kopiuj JSON'}
              </GlassButton>
            </div>
            <p className="text-[11px] opacity-70">Antigravity, Cursor, Windsurf, Claude Code, VS Code</p>
            <pre className="font-mono-code overflow-x-auto rounded-xl bg-black/75 p-2.5 text-[11px] leading-relaxed text-sky-200">
              {httpJson}
            </pre>
          </div>

          <div className="flex flex-col gap-2 rounded-2xl border border-black/10 bg-black/5 p-3 dark:border-white/12 dark:bg-white/6">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold">2. Stdio (auto-start)</span>
              <GlassButton
                size="sm"
                pull={false}
                icon={copiedWhich === 'stdio' ? <Check /> : <Copy />}
                onClick={() => copySnippet('stdio', stdioJson)}
              >
                {copiedWhich === 'stdio' ? 'Skopiowano' : 'Kopiuj JSON'}
              </GlassButton>
            </div>
            <p className="text-[11px] opacity-70">Claude Desktop, Cursor, Antigravity (juz zarejestrowano!)</p>
            <pre className="font-mono-code overflow-x-auto rounded-xl bg-black/75 p-2.5 text-[11px] leading-relaxed text-emerald-200">
              {stdioJson}
            </pre>
          </div>
        </div>

        <div className="rounded-2xl border border-black/10 bg-black/5 p-3 dark:border-white/12 dark:bg-white/6">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold">
            <Cpu className="size-3.5 text-sky-400" />
            <span>Dostepne narzedzia MCP ({MCP_TOOL_NAMES.length})</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {MCP_TOOL_NAMES.map((t) => (
              <span
                key={t}
                className="font-mono-code rounded-full border border-black/10 bg-white/50 px-2.5 py-0.5 text-[10.5px] dark:border-white/12 dark:bg-white/8"
              >
                {t}
              </span>
            ))}
          </div>
        </div>

        <GlassDialogFooter>
          <GlassDialogClose variant="solid">Gotowe</GlassDialogClose>
        </GlassDialogFooter>
      </GlassDialogContent>
    </GlassDialog>
  )
}
