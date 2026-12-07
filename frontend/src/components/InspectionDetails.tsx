import type { InspectResponse } from '../api/types'
import { formatDuration } from '../lib/format'
import { platformLabel } from '../lib/labels'

interface DetailProps {
  label: string
  value: string
  className?: string
}

function Detail({ label, value, className }: DetailProps) {
  return (
    <div className={`min-w-0 ${className ?? ''}`}>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-1 break-words text-sm text-copy">{value}</dd>
    </div>
  )
}

interface InspectionDetailsProps {
  inspection: InspectResponse
  formatLabel: string | null
}

export function InspectionDetails({ inspection, formatLabel }: InspectionDetailsProps) {
  const duration = formatDuration(inspection.duration_seconds)

  return (
    <section aria-label="Video details" className="border-t border-hairline pt-4 sm:pt-5">
      {inspection.author && <p className="break-words text-sm text-muted">{inspection.author}</p>}

      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 sm:mt-4 sm:grid-cols-3 sm:gap-4">
        <Detail label="Platform" value={platformLabel(inspection.platform)} />
        <Detail label="Length" value={duration ?? 'Not shared'} />
        <Detail
          className="col-span-2 sm:col-span-1"
          label="Quality and format"
          value={formatLabel ?? 'No options shared by this provider'}
        />
      </dl>

      <p className="mt-4 break-all text-xs leading-5 text-muted/75 sm:mt-5">
        {inspection.canonical_url}
      </p>
    </section>
  )
}
