import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError } from '../lib/api'
import type { VisionCandidate, VisionCapture } from '../lib/types'
import { Alert, Field } from './ui'

interface BlisterCountProposal {
  capture_id: string
  visible_tablet_count: number | null
  confidence: number
  medicine_text: string | null
  uncertain: boolean
  notes: string
  provider_model: string
  requires_human_confirmation: boolean
}

interface Props {
  /** Called when a human picked a medicine (camera capture or manual entry). */
  onPicked?: (candidate: VisionCandidate, source: 'capture' | 'manual') => void
  activeMedicine?: { id: number; name: string }
  onBlisterCountAccepted?: (count: number) => void
  onBarcodeScanned?: (barcode: string) => void
}

const MATCH_LABEL: Record<VisionCandidate['match_type'], string> = {
  barcode_exact: 'barcode match',
  barcode_partial: 'partial barcode match',
  name: 'name match',
}

/**
 * Camera capture with local OCR.
 *
 * The frame is sent to the backend, recognised locally and turned into
 * *candidates*. A human always confirms the result — nothing is ever created
 * or written to stock automatically. The manual entry below stays available
 * in every situation (no camera, no OCR engine, unreadable picture).
 */
export default function CameraCapture({ onPicked, activeMedicine, onBlisterCountAccepted, onBarcodeScanned }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const streamRef = useRef<MediaStream | null>(null)
  // Guard async actions synchronously: disabled buttons alone do not stop two
  // clicks arriving before React has rendered the busy state.
  const actionLockRef = useRef(false)
  const [cameraOn, setCameraOn] = useState(false)
  const [cameraDevices, setCameraDevices] = useState<MediaDeviceInfo[]>([])
  const [selectedCameraId, setSelectedCameraId] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [candidates, setCandidates] = useState<VisionCandidate[]>([])
  const [captureId, setCaptureId] = useState<string | null>(null)
  const [ocrText, setOcrText] = useState('')
  const [manualText, setManualText] = useState('')
  const [blisterCount, setBlisterCount] = useState<BlisterCountProposal | null>(null)
  const [barcodeNotice, setBarcodeNotice] = useState<string | null>(null)

  const stopTracks = useCallback(() => {
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
  }, [])

  const stopCamera = useCallback(() => {
    stopTracks()
    if (videoRef.current) videoRef.current.srcObject = null
    setCameraOn(false)
  }, [stopTracks])

  // Discover USB, built-in and other browser-visible cameras. Device labels are
  // usually available after camera permission has been granted.
  const refreshCameraDevices = useCallback(async () => {
    if (!navigator.mediaDevices?.enumerateDevices) return
    const devices = await navigator.mediaDevices.enumerateDevices()
    const cameras = devices.filter((device) => device.kind === 'videoinput')
    setCameraDevices(cameras)
    if (selectedCameraId && !cameras.some((device) => device.deviceId === selectedCameraId)) {
      setSelectedCameraId('')
    }
  }, [selectedCameraId])

  useEffect(() => {
    void refreshCameraDevices().catch(() => undefined)
    return stopTracks
  }, [refreshCameraDevices, stopTracks])

  const startCamera = async () => {
    setError(null)
    setNotice(null)
    if (!navigator.mediaDevices?.getUserMedia) {
      setError('This browser does not offer a camera. Use the manual entry below.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: selectedCameraId
          ? { deviceId: { exact: selectedCameraId } }
          : { facingMode: { ideal: 'environment' } },
      })
      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        try {
          await videoRef.current.play()
        } catch {
          /* autoplay restrictions — the frame is still captured */
        }
      }
      setCameraOn(true)
      await refreshCameraDevices().catch(() => undefined)
    } catch {
      setError('The camera could not be started (no permission or no device). Use the manual entry below.')
    }
  }

  const captureFrame = async () => {
    const video = videoRef.current
    if (!video) return
    setBusy(true)
    setError(null)
    setNotice(null)
    setBlisterCount(null)
    try {
      const canvas = document.createElement('canvas')
      canvas.width = video.videoWidth || 640
      canvas.height = video.videoHeight || 480
      const context = canvas.getContext('2d')
      if (!context) throw new ApiError(0, 'The camera frame could not be read.', 'capture_failed')
      context.drawImage(video, 0, 0, canvas.width, canvas.height)
      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9))
      if (!blob) throw new ApiError(0, 'The camera frame could not be encoded.', 'capture_failed')

      const form = new FormData()
      form.append('file', blob, 'capture.jpg')
      const capture = await api.postFile<VisionCapture>('/api/vision/captures', form)
      setCaptureId(capture.capture_id)
      setCandidates(capture.candidates)
      setOcrText(capture.ocr_text)
      if (capture.candidates.length === 0) {
        setNotice('Nothing in the picture could be matched. Try a closer picture or use the manual entry.')
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'The picture could not be processed.')
    } finally {
      setBusy(false)
    }
  }

  const scanBarcodeFromCamera = async () => {
    const video = videoRef.current
    if (!video || !onBarcodeScanned) return
    const BarcodeDetectorApi = (window as Window & {
      BarcodeDetector?: new (options?: { formats?: string[] }) => {
        detect: (source: CanvasImageSource) => Promise<Array<{ rawValue: string }>>
      }
    }).BarcodeDetector
    if (!BarcodeDetectorApi) {
      setError('Barcode reading by camera is not supported in this browser. Use a USB/Bluetooth barcode scanner or the barcode input field.')
      return
    }
    setBusy(true)
    setError(null)
    setBarcodeNotice(null)
    try {
      const detector = new BarcodeDetectorApi({ formats: ['ean_13', 'ean_8', 'upc_a', 'upc_e', 'code_128', 'code_39', 'itf', 'qr_code'] })
      const codes = await detector.detect(video)
      const value = codes[0]?.rawValue?.trim()
      if (!value) {
        setBarcodeNotice('No barcode detected. Bring the label closer, improve lighting, and try again.')
        return
      }
      onBarcodeScanned(value)
      setBarcodeNotice('Barcode detected: ' + value)
    } catch {
      setError('Could not read the barcode from this camera frame. Try again or use a USB/Bluetooth scanner.')
    } finally {
      setBusy(false)
    }
  }

  const countBlister = async () => {
    if (!captureId || actionLockRef.current) return
    actionLockRef.current = true
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const result = await api.post<BlisterCountProposal>('/api/vision/captures/' + captureId + '/count-blister')
      setBlisterCount(result)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'The blister could not be counted.')
    } finally {
      actionLockRef.current = false
      setBusy(false)
    }
  }

  const acceptBlisterCount = async () => {
    if (!captureId || !activeMedicine || !onBlisterCountAccepted || !blisterCount || actionLockRef.current) return
    const match = candidates.find((candidate) => candidate.medicine_id === activeMedicine.id)
    if (candidates.length > 0 && !match) { setError('Medicine mismatch. Nothing was added.'); return }
    if (blisterCount.visible_tablet_count === null || blisterCount.uncertain || blisterCount.confidence < 0.75) {
      setError('AI confidence is too low. Retake the picture or flag it for review.'); return
    }
    actionLockRef.current = true
    setBusy(true); setError(null)
    try {
      await api.post(`/api/vision/captures/${captureId}/confirm`, { decision: 'confirm', medicine_id: activeMedicine.id })
      onBlisterCountAccepted(blisterCount.visible_tablet_count)
      setCandidates([]); setBlisterCount(null); setCaptureId(null); setOcrText('')
      setNotice(`Added ${blisterCount.visible_tablet_count} tablets to the unsaved count for ${activeMedicine.name}. Save the count to record it.`)
    } catch (err) { setError(err instanceof ApiError ? err.message : 'The count could not be accepted.') }
    finally { actionLockRef.current = false; setBusy(false) }
  }

  const confirmCandidate = async (candidate: VisionCandidate) => {
    if (!captureId || actionLockRef.current) return
    actionLockRef.current = true
    setBusy(true)
    setError(null)
    try {
      await api.post(`/api/vision/captures/${captureId}/confirm`, {
        decision: 'confirm',
        medicine_id: candidate.medicine_id,
      })
      setCandidates([])
      setBlisterCount(null)
      setCaptureId(null)
      setOcrText('')
      setNotice(`Confirmed: ${candidate.name}. The picture was deleted.`)
      onPicked?.(candidate, 'capture')
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'The identification could not be confirmed.')
    } finally {
      actionLockRef.current = false
      setBusy(false)
    }
  }

  const searchManual = async () => {
    const text = manualText.trim()
    if (!text) return
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const found = await api.post<VisionCandidate[]>('/api/vision/scan-text', { text })
      setCaptureId(null)
      setBlisterCount(null)
      setOcrText('')
      setCandidates(found)
      if (found.length === 0) {
        setNotice('No medicine matches that text. Check the spelling or search in the medicine list.')
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'The search failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <div className="card">
        <h2>Camera</h2>
        <p className="muted">
          OCR reads medicine text on the server. If you request a blister count, the image is sent to the
          configured vision AI provider to estimate visible tablets. Review the estimate yourself; it never
          updates stock automatically.
        </p>
        {cameraDevices.length > 0 && !cameraOn && (
          <Field label="Camera device" hint="Choose a USB/external camera or the built-in camera connected to this device.">
            <select value={selectedCameraId} onChange={(event) => setSelectedCameraId(event.target.value)}>
              <option value="">Automatic / rear camera</option>
              {cameraDevices.map((device, index) => (
                <option key={device.deviceId || index} value={device.deviceId}>
                  {device.label || `Camera ${index + 1}`}
                </option>
              ))}
            </select>
          </Field>
        )}
        <video ref={videoRef} className="camera-preview" muted playsInline data-testid="camera-preview" />
        {barcodeNotice && <Alert kind="info">{barcodeNotice}</Alert>}
        <div className="btn-row mt">
          {cameraOn ? (
            <>
              <button className="btn" onClick={() => void captureFrame()} disabled={busy}>
                {busy ? 'Reading picture…' : 'Capture frame'}
              </button>
              {onBarcodeScanned && <button className="btn btn-ghost" onClick={() => void scanBarcodeFromCamera()} disabled={busy}>Read barcode</button>}
              <button className="btn btn-ghost" onClick={stopCamera} disabled={busy}>
                Stop camera
              </button>
            </>
          ) : (
            <button className="btn" onClick={() => void startCamera()} disabled={busy}>
              Start camera
            </button>
          )}
        </div>
      </div>

      {error && <Alert kind="error">{error}</Alert>}
      {notice && <Alert kind="info">{notice}</Alert>}

      {captureId && (
        <div className="card">
          <h2>Blister tablet count</h2>
          <p className="muted">Put all cut blister pieces of the active medicine into the tray together. Never mix different medicines. Spread pieces apart so tablets are visible. AI counts visible tablets across the whole tray; it will not guess hidden or covered tablets. The captured image is sent to the configured AI provider.</p>
          <button className="btn" onClick={() => void countBlister()} disabled={busy}>
            {busy ? 'Analyzing blister…' : 'Count visible tablets'}
          </button>
          {blisterCount && (
            <div className="mt">
              <h3>{blisterCount.visible_tablet_count === null ? 'Count unavailable' : blisterCount.visible_tablet_count + ' visible tablets'}</h3>
              <p>AI confidence: {(blisterCount.confidence * 100).toFixed(0)}%</p>
              {blisterCount.medicine_text && <p>Text detected: {blisterCount.medicine_text}</p>}
              {blisterCount.notes && <p>{blisterCount.notes}</p>}
              {blisterCount.uncertain && <Alert kind="warning">The AI is uncertain. Retake or review the image before accepting any count.</Alert>}
              <Alert kind="info">This is only a proposal. It has not been added to an audit or stock; human confirmation is required.</Alert>
              {activeMedicine && onBlisterCountAccepted && ((candidates.length === 0 || candidates.some((candidate) => candidate.medicine_id === activeMedicine.id)) ? <div className="mt"><Alert kind="success">{candidates.length === 0 ? <>Confirm that every blister piece in the tray is <strong>{activeMedicine.name}</strong>.</> : <>Medicine matches the active count: <strong>{activeMedicine.name}</strong>.</>}</Alert><button className="btn" onClick={() => void acceptBlisterCount()} disabled={busy || blisterCount.visible_tablet_count === null || blisterCount.uncertain || blisterCount.confidence < 0.75}>Confirm medicine and add {blisterCount.visible_tablet_count ?? '—'} tablets</button></div> : <Alert kind="warning">Medicine mismatch or no reliable match for {activeMedicine.name}. Nothing was added.</Alert>)}
            </div>
          )}
        </div>
      )}

      {ocrText && (
        <div className="card">
          <h2>Recognised text</h2>
          <div className="mono">{ocrText}</div>
        </div>
      )}

      {candidates.length > 0 && (
        <div className="card">
          <h2>Possible matches — please confirm</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Medicine</th>
                  <th>Generic</th>
                  <th>Strength</th>
                  <th>Barcode</th>
                  <th>Match</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {candidates.map((candidate) => (
                  <tr key={candidate.medicine_id}>
                    <td>{candidate.name}</td>
                    <td>{candidate.generic_name ?? '—'}</td>
                    <td>{candidate.strength ?? '—'}</td>
                    <td className="mono">{candidate.barcode ?? '—'}</td>
                    <td className="muted">{MATCH_LABEL[candidate.match_type]}</td>
                    <td className="right">
                      {captureId ? (
                        <button
                          className="btn btn-sm"
                          onClick={() => void confirmCandidate(candidate)}
                          disabled={busy || (!!activeMedicine && !!onBlisterCountAccepted && candidate.medicine_id !== activeMedicine.id)}
                        >
                          Confirm
                        </button>
                      ) : (
                        <button
                          className="btn btn-sm"
                          onClick={() => onPicked?.(candidate, 'manual')}
                          disabled={busy}
                        >
                          Use this medicine
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card">
        <h2>Manual entry</h2>
        <Field label="Barcode or medicine name" hint="Always available — even without a camera or OCR engine.">
          <input
            value={manualText}
            onChange={(e) => setManualText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void searchManual()
            }}
            placeholder="e.g. 8901234567890 or Paracetamol"
          />
        </Field>
        <div className="btn-row">
          <button className="btn" onClick={() => void searchManual()} disabled={busy || !manualText.trim()}>
            {busy ? 'Searching…' : 'Search'}
          </button>
        </div>
      </div>
    </div>
  )
}
