import { Check, CircleHelp, LockKeyhole } from 'lucide-react'
import type { CapabilityStatus, HealthResponse, InspectResponse } from '../api/types'
import { capabilityLabel, platformLabel, savingMessage } from '../lib/labels'

interface StatusRowProps {
  label: string
  status: CapabilityStatus | null
}

function StatusRow({ label, status }: StatusRowProps) {
  const tone =
    status === 'available'
      ? 'text-good'
      : status === 'not_implemented' || status === 'not_configured'
        ? 'text-caution'
        : 'text-muted'
  const Icon =
    status === 'available'
      ? Check
      : status === 'not_implemented' || status === 'not_configured'
        ? LockKeyhole
        : CircleHelp

  return (
    <div className="flex items-start justify-between gap-3 py-2 sm:py-2.5">
      <span className="text-[13px] text-muted sm:text-sm">{label}</span>
      <span className={`inline-flex min-w-0 items-start gap-1.5 text-right text-[13px] sm:gap-2 sm:text-sm ${tone}`}>
        <Icon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        {status ? capabilityLabel(status) : 'Checking server'}
      </span>
    </div>
  )
}

interface ProviderStatusProps {
  inspection: InspectResponse
  health: HealthResponse | null
}

export function ProviderStatus({ inspection, health }: ProviderStatusProps) {
  const provider = health?.providers.find((item) => item.platform === inspection.platform)

  return (
    <section className="border-t border-hairline pt-4 sm:pt-5">
      <h2 className="text-[15px] font-semibold tracking-[-0.01em] sm:text-base">
        Availability for {platformLabel(inspection.platform)}
      </h2>

      <div className="mt-2.5 divide-y divide-hairline/60 sm:mt-3">
        <StatusRow label="Link check" status={provider?.url_validation.status ?? null} />
        <StatusRow label="Video details" status={provider?.metadata_inspection.status ?? null} />
        <StatusRow
          label="Saving videos"
          status={inspection.download_capability_status}
        />
      </div>

      <p className="mt-2.5 text-sm leading-6 text-muted sm:mt-3">
        {savingMessage(inspection.platform, inspection.download_capability_status)}
      </p>
    </section>
  )
}
