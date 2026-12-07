import { Clapperboard } from 'lucide-react'
import type { HealthResponse } from '../api/types'

interface AppHeaderProps {
  health: HealthResponse | null
  healthError: string | null
}

export function AppHeader({ health, healthError }: AppHeaderProps) {
  const connected = health?.status === 'ok'
  const indicator = connected ? 'bg-good' : 'bg-caution'
  const shortStatus = connected ? 'Online' : healthError ? 'Offline' : 'Checking'
  const fullStatus = connected ? 'Server connected' : healthError ? 'Server offline' : 'Checking server'

  return (
    <header className="sticky top-0 z-30 border-b border-hairline/70 bg-ink/85 backdrop-blur [padding-top:env(safe-area-inset-top)]">
      <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:gap-4 sm:px-8 sm:py-4">
        <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
          <span className="grid size-8 shrink-0 place-items-center rounded-[10px] border border-accent/40 bg-accent/10 text-accent-soft sm:size-9">
            <Clapperboard className="size-4 sm:size-[18px]" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="text-[15px] font-semibold tracking-[-0.02em]">VidMax</p>
            <p className="hidden truncate text-xs text-muted sm:block">Runs on your machine</p>
          </div>
        </div>

        <div
          className="flex shrink-0 items-center gap-2 text-xs text-muted"
          aria-live="polite"
          aria-label={`Server status: ${fullStatus}`}
        >
          <span className={`size-1.5 rounded-full ${indicator}`} aria-hidden="true" />
          <span className="sm:hidden">{shortStatus}</span>
          <span className="hidden sm:inline">{fullStatus}</span>
        </div>
      </div>
    </header>
  )
}
