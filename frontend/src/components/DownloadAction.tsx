import { Download, LoaderCircle, LockKeyhole } from 'lucide-react'
import type { Platform, VideoFormatResponse } from '../api/types'
import { formatBytes } from '../lib/format'
import { platformLabel } from '../lib/labels'

type TargetFormat = 'mp4' | 'mp3'

interface DownloadActionProps {
  platform: Platform
  canSave: boolean
  formats: VideoFormatResponse[]
  selectedFormatId: string | null
  targetFormat: TargetFormat
  authorizationConfirmed: boolean
  starting: boolean
  error: string | null
  onSelectFormat: (formatId: string) => void
  onTargetFormatChange: (format: TargetFormat) => void
  onAuthorizationChange: (confirmed: boolean) => void
  onStart: () => void
}

function formatDetails(format: VideoFormatResponse): string {
  return [
    format.container.toUpperCase(),
    format.codec.toUpperCase(),
    format.bitrate_kbps ? `${format.bitrate_kbps} kbps` : null,
    formatBytes(format.filesize_bytes),
  ]
    .filter(Boolean)
    .join(' · ')
}

export function DownloadAction({
  platform,
  canSave,
  formats,
  selectedFormatId,
  targetFormat,
  authorizationConfirmed,
  starting,
  error,
  onSelectFormat,
  onTargetFormatChange,
  onAuthorizationChange,
  onStart,
}: DownloadActionProps) {
  const name = platformLabel(platform)

  if (!canSave || formats.length === 0) {
    return (
      <section className="border-t border-hairline pt-4 sm:pt-5">
        <div className="flex items-start gap-3">
          <LockKeyhole className="mt-0.5 size-4 shrink-0 text-caution" aria-hidden="true" />
          <div>
            <h2 className="text-base font-semibold tracking-[-0.01em]">Downloads are unavailable</h2>
            <p className="mt-1 text-sm leading-6 text-muted">
              This server hasn’t enabled saving from {name} yet. Ask the server owner to enable the{' '}
              {name} download adapter.
            </p>
          </div>
        </div>
        {error && (
          <p role="alert" className="mt-3 text-sm leading-6 text-bad">
            {error}
          </p>
        )}
      </section>
    )
  }

  const ready =
    (targetFormat === 'mp3' || Boolean(selectedFormatId)) && authorizationConfirmed && !starting

  return (
    <section className="border-t border-hairline pt-4 sm:pt-5">
      <h2 className="text-[15px] font-semibold tracking-[-0.01em] sm:text-base">Save this video</h2>
      <p className="mt-1 text-sm leading-6 text-muted">
        Choose a format. VidMax saves the selected format on this device.
      </p>
      {platform === 'facebook' && (
        <p className="mt-2 text-sm leading-6 text-caution">
          Only public videos are supported. Private or login-only videos will fail.
        </p>
      )}

      <fieldset className="mt-3 sm:mt-4">
        <legend className="text-xs text-muted">Save as</legend>
        <div className="mt-2 grid grid-cols-1 gap-2 min-[400px]:grid-cols-2">
          <label className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-hairline bg-panel/40 px-3 py-2.5 transition-colors hover:border-accent/60 has-[:checked]:border-accent has-[:checked]:bg-accent/5 sm:gap-3 sm:py-3">
            <input
              type="radio"
              name="target-format"
              value="mp4"
              checked={targetFormat === 'mp4'}
              onChange={() => onTargetFormatChange('mp4')}
              className="mt-1 size-4 shrink-0 accent-accent"
            />
            <span className="min-w-0">
              <span className="block text-sm font-medium text-copy">MP4 video</span>
              <span className="mt-0.5 block text-xs text-muted">Video with audio</span>
            </span>
          </label>
          <label className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-hairline bg-panel/40 px-3 py-2.5 transition-colors hover:border-accent/60 has-[:checked]:border-accent has-[:checked]:bg-accent/5 sm:gap-3 sm:py-3">
            <input
              type="radio"
              name="target-format"
              value="mp3"
              checked={targetFormat === 'mp3'}
              onChange={() => onTargetFormatChange('mp3')}
              className="mt-1 size-4 shrink-0 accent-accent"
            />
            <span className="min-w-0">
              <span className="block text-sm font-medium text-copy">MP3 audio</span>
              <span className="mt-0.5 block text-xs text-muted">Audio · 320 kbps</span>
            </span>
          </label>
        </div>
      </fieldset>

      {targetFormat === 'mp4' && (
        <fieldset className="mt-3 space-y-2 sm:mt-4">
          <legend className="text-xs text-muted">Video format</legend>
          {formats.map((format) => (
            <label
              key={format.id}
              className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-hairline bg-panel/40 px-3 py-2.5 transition-colors hover:border-accent/60 has-[:checked]:border-accent has-[:checked]:bg-accent/5 sm:gap-3 sm:py-3"
            >
              <input
                type="radio"
                name="video-format"
                value={format.id}
                checked={selectedFormatId === format.id}
                onChange={() => onSelectFormat(format.id)}
                className="mt-1 size-4 shrink-0 accent-accent"
              />
              <span className="min-w-0">
                <span className="block text-sm font-medium text-copy">{format.label}</span>
                <span className="mt-0.5 block break-words text-xs text-muted">
                  {formatDetails(format)}
                </span>
              </span>
            </label>
          ))}
        </fieldset>
      )}

      <label className="mt-4 flex cursor-pointer items-start gap-2.5 text-[13px] leading-5 text-muted sm:gap-3 sm:text-sm sm:leading-6">
        <input
          type="checkbox"
          checked={authorizationConfirmed}
          onChange={(event) => onAuthorizationChange(event.target.checked)}
          className="mt-0.5 size-4 shrink-0 accent-accent sm:mt-1"
        />
        <span>I confirm I’m allowed to save this video for personal use.</span>
      </label>

      <button
        type="button"
        onClick={onStart}
        disabled={!ready}
        className="mt-4 inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-accent px-5 text-[15px] font-semibold text-ink transition-colors hover:bg-accent-soft disabled:cursor-not-allowed disabled:bg-hairline disabled:text-muted sm:w-auto"
      >
        {starting ? (
          <>
            <LoaderCircle className="size-[18px] animate-spin" aria-hidden="true" />
            Starting
          </>
        ) : (
          <>
            <Download className="size-[18px]" aria-hidden="true" />
            {targetFormat === 'mp3' ? 'Extract MP3' : 'Start download'}
          </>
        )}
      </button>
      {error && (
        <p role="alert" className="mt-3 text-sm leading-6 text-bad">
          {error}
        </p>
      )}
    </section>
  )
}
