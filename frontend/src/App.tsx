import { RotateCcw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { vidmaxApi } from './api/vidmaxApi'
import type { InspectResponse } from './api/types'
import { AppHeader } from './components/AppHeader'
import { DownloadAction } from './components/DownloadAction'
import { InspectionDetails } from './components/InspectionDetails'
import { JobPanel } from './components/JobPanel'
import { PreviewStage } from './components/PreviewStage'
import { ProviderStatus } from './components/ProviderStatus'
import { UrlForm } from './components/UrlForm'
import { useHealth } from './hooks/useHealth'
import { useJobPolling } from './hooks/useJobPolling'
import { describeError } from './lib/labels'
import { validateVideoUrl } from './lib/validation'

export default function App() {
  const [url, setUrl] = useState('')
  const [inspection, setInspection] = useState<InspectResponse | null>(null)
  const [inspecting, setInspecting] = useState(false)
  const [inspectError, setInspectError] = useState<string | null>(null)
  const [inspectionKey, setInspectionKey] = useState(0)
  const [starting, setStarting] = useState(false)
  const [downloadError, setDownloadError] = useState<string | null>(null)
  const [selectedFormatId, setSelectedFormatId] = useState<string | null>(null)
  const [authorizationConfirmed, setAuthorizationConfirmed] = useState(false)
  const [targetFormat, setTargetFormat] = useState<'mp4' | 'mp3'>('mp4')

  const inspectController = useRef<AbortController | null>(null)
  const downloadController = useRef<AbortController | null>(null)

  const { health, error: healthError } = useHealth()
  const { job, error: pollingError, startJob, clearJob } = useJobPolling()

  useEffect(() => {
    return () => {
      inspectController.current?.abort()
      downloadController.current?.abort()
    }
  }, [])

  const canSave =
    inspection?.downloadable === true &&
    inspection.download_capability_status === 'available' &&
    inspection.formats.length > 0

  const selectedFormat = inspection?.formats.find((format) => format.id === selectedFormatId) ?? null
  const formatLabel = targetFormat === 'mp3' ? 'MP3 audio · 320 kbps' : (selectedFormat?.label ?? null)

  const handleInspect = async () => {
    const validationError = validateVideoUrl(url)
    if (validationError) {
      setInspectError(validationError)
      setInspection(null)
      clearJob()
      return
    }

    inspectController.current?.abort()
    const controller = new AbortController()
    inspectController.current = controller

    setInspecting(true)
    setInspectError(null)
    setInspection(null)
    setDownloadError(null)
    setSelectedFormatId(null)
    setAuthorizationConfirmed(false)
    setTargetFormat('mp4')
    clearJob()

    try {
      const result = await vidmaxApi.inspectVideo(url.trim(), controller.signal)
      if (controller.signal.aborted) return
      setInspection(result)
      setSelectedFormatId(result.recommended_format_id ?? result.formats[0]?.id ?? null)
      setAuthorizationConfirmed(false)
      setInspectionKey((value) => value + 1)
    } catch (error: unknown) {
      if (!controller.signal.aborted) setInspectError(describeError(error))
    } finally {
      if (!controller.signal.aborted) setInspecting(false)
    }
  }

  const handleStartDownload = async () => {
    if (!inspection || !canSave || !authorizationConfirmed) return
    if (targetFormat === 'mp4' && !selectedFormatId) return

    downloadController.current?.abort()
    const controller = new AbortController()
    downloadController.current = controller

    setStarting(true)
    setDownloadError(null)

    try {
      const created = await vidmaxApi.createDownload(
        {
          url: inspection.canonical_url,
          ...(targetFormat === 'mp4' && selectedFormatId ? { format_id: selectedFormatId } : {}),
          target_format: targetFormat,
          authorization: {
            authorized: true,
            basis: 'user_attestation',
            reference: inspection.video_id ?? inspection.canonical_url,
          },
        },
        controller.signal,
      )
      if (controller.signal.aborted) return
      startJob(created)
    } catch (error: unknown) {
      if (!controller.signal.aborted) setDownloadError(describeError(error))
    } finally {
      if (!controller.signal.aborted) setStarting(false)
    }
  }

  const handleReset = () => {
    inspectController.current?.abort()
    downloadController.current?.abort()
    setUrl('')
    setInspection(null)
    setInspectError(null)
    setDownloadError(null)
    setInspecting(false)
    setStarting(false)
    setSelectedFormatId(null)
    setAuthorizationConfirmed(false)
    setTargetFormat('mp4')
    clearJob()
  }

  const fileUrl = job ? vidmaxApi.getFileUrl(job) : null

  return (
    <div className="min-h-dvh">
      <AppHeader health={health} healthError={healthError} />

      <main className="mx-auto w-full max-w-6xl px-4 pb-[calc(4rem+env(safe-area-inset-bottom))] pt-8 sm:px-8 sm:pb-16 sm:pt-14">
        <div className="grid items-start gap-8 sm:gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.02fr)] lg:gap-14">
          <section className="min-w-0">
            <h1 className="max-w-[15ch] text-[clamp(2.1rem,9vw,4.1rem)] font-semibold leading-[1.05] tracking-[-0.045em] sm:max-w-[13ch]">
              Save videos. Keep them yours.
            </h1>
            <p className="mt-4 max-w-[52ch] text-sm leading-6 text-muted sm:mt-5 sm:text-base sm:leading-7">
              Paste a YouTube link or a public Facebook video. VidMax checks the link and shows what
              this server can do. Files stay on this device when saving is available.
            </p>

            <UrlForm
              value={url}
              loading={inspecting}
              error={inspectError}
              onChange={setUrl}
              onSubmit={() => void handleInspect()}
            />
          </section>

          <section className="min-w-0">
            <div className="overflow-hidden rounded-xl border border-hairline bg-panel/70 p-2.5 sm:rounded-2xl sm:p-4">
              <PreviewStage inspection={inspection} loading={inspecting} />

              <div className="px-1.5 pb-1.5 pt-4 sm:px-3 sm:pb-3 sm:pt-5">
                {inspection ? (
                  <div key={inspectionKey} className="frame-arrive space-y-4 sm:space-y-5">
                    <div className="flex justify-end">
                      <button
                        type="button"
                        onClick={handleReset}
                        className="inline-flex min-h-11 items-center gap-2 rounded-lg px-2.5 text-sm text-muted transition-colors hover:bg-hairline/50 hover:text-copy sm:px-3"
                      >
                        <RotateCcw className="size-4" aria-hidden="true" />
                        Start over
                      </button>
                    </div>

                    <InspectionDetails inspection={inspection} formatLabel={formatLabel} />
                    <ProviderStatus inspection={inspection} health={health} />
                    <DownloadAction
                      platform={inspection.platform}
                      canSave={canSave}
                      formats={inspection.formats}
                      selectedFormatId={selectedFormatId}
                      targetFormat={targetFormat}
                      authorizationConfirmed={authorizationConfirmed}
                      starting={starting}
                      error={downloadError}
                      onSelectFormat={setSelectedFormatId}
                      onTargetFormatChange={setTargetFormat}
                      onAuthorizationChange={setAuthorizationConfirmed}
                      onStart={() => void handleStartDownload()}
                    />
                    {job && (
                      <JobPanel job={job} fileUrl={fileUrl} pollingError={pollingError} />
                    )}
                  </div>
                ) : (
                  <p className="px-1 pb-2 text-sm leading-6 text-muted">
                    Link details, availability, and download progress appear here.
                  </p>
                )}
              </div>
            </div>
          </section>
        </div>
      </main>
    </div>
  )
}
