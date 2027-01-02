"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import jsQR from "jsqr"
import { QrCode } from "lucide-react"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { BannerPattern } from "@/components/banner-pattern"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import {
  attendanceEventUrl,
  parseAttendanceQr,
} from "@/features/events/lib/attendance-qr"

type QrDetector = {
  detect: (source: HTMLVideoElement) => Promise<Array<{ rawValue: string }>>
}
type QrWindow = Window & {
  BarcodeDetector?: new (options: { formats: string[] }) => QrDetector
}

/**
 * Reads a coordinator's check-in or check-out QR code with the camera, an
 * image or pasted contents, then opens that event day for the volunteer to
 * confirm. Mount it fresh for each opening (see `ScanAttendanceButton`).
 */
export function AttendanceQrScannerDialog({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const [scanError, setScanError] = useState("")
  const [scanHint, setScanHint] = useState("")
  const [scannerSupported, setScannerSupported] = useState<boolean | null>(null)
  const [manualQrPayload, setManualQrPayload] = useState("")
  const [readingQrImage, setReadingQrImage] = useState(false)
  const videoRef = useRef<HTMLVideoElement>(null)
  const scanHandlingRef = useRef(false)
  const payloadDetectedRef = useRef(false)
  const submitScanRef = useRef<(payload: string) => void>(() => undefined)
  const imageReadIdRef = useRef(0)

  const closeScanner = () => {
    imageReadIdRef.current += 1
    setReadingQrImage(false)
    onOpenChange(false)
  }
  const openAttendanceQr = useCallback((value: string) => {
    const intent = parseAttendanceQr(value)
    if (!intent) {
      setScanError(
        "This is not a valid VMIS attendance QR code. Scan the event’s check-in or check-out code."
      )
      scanHandlingRef.current = false
      payloadDetectedRef.current = true
      return
    }
    setScanError("")
    payloadDetectedRef.current = true
    window.location.assign(attendanceEventUrl(intent))
  }, [])
  useEffect(() => {
    submitScanRef.current = openAttendanceQr
  }, [openAttendanceQr])

  const readQrImage = async (file: File | undefined) => {
    if (!file) return
    const readId = ++imageReadIdRef.current
    setScanError("")
    setScanHint("")
    setReadingQrImage(true)
    scanHandlingRef.current = true
    try {
      if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
        throw new Error("Choose a PNG, JPEG, or WebP image of the QR code.")
      }
      if (file.size > 10 * 1024 * 1024) {
        throw new Error("Choose an image smaller than 10 MB.")
      }
      if (!("createImageBitmap" in window)) {
        throw new Error("This browser cannot read QR images.")
      }
      const bitmap = await createImageBitmap(file)
      try {
        const canvas = document.createElement("canvas")
        const context = canvas.getContext("2d", { willReadFrequently: true })
        if (!context) throw new Error("This browser cannot read QR images.")
        const scale = Math.min(1, 2048 / Math.max(bitmap.width, bitmap.height))
        canvas.width = Math.max(1, Math.round(bitmap.width * scale))
        canvas.height = Math.max(1, Math.round(bitmap.height * scale))
        context.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
        const frame = context.getImageData(0, 0, canvas.width, canvas.height)
        const payload = jsQR(frame.data, frame.width, frame.height, {
          inversionAttempts: "attemptBoth",
        })?.data
        if (!payload) {
          throw new Error(
            "No readable QR code was found. Try a clearer, uncropped image."
          )
        }
        if (readId !== imageReadIdRef.current) return
        payloadDetectedRef.current = true
        submitScanRef.current(payload)
      } finally {
        bitmap.close()
      }
    } catch (error) {
      if (readId === imageReadIdRef.current) {
        setScanError(
          error instanceof Error ? error.message : "Could not read this image."
        )
        scanHandlingRef.current = false
      }
    } finally {
      if (readId === imageReadIdRef.current) setReadingQrImage(false)
    }
  }

  useEffect(() => {
    if (!open) return
    let stopped = false
    let stream: MediaStream | null = null
    let timer: number | undefined
    let hintTimer: number | undefined
    let nativePending = false
    scanHandlingRef.current = false
    payloadDetectedRef.current = false
    const Detector = (window as QrWindow).BarcodeDetector
    if (!navigator.mediaDevices?.getUserMedia) {
      const errorTimer = window.setTimeout(() => {
        setScannerSupported(false)
        setScanError(
          "Camera access is unavailable. Open the app on localhost or HTTPS, or paste the QR contents below."
        )
      }, 0)
      return () => window.clearTimeout(errorTimer)
    }
    let detector: QrDetector | null = null
    try {
      if (Detector) detector = new Detector({ formats: ["qr_code"] })
    } catch {
      // Use the image decoder when the browser cannot detect QR codes natively.
    }
    const canvas = document.createElement("canvas")
    const context = canvas.getContext("2d", { willReadFrequently: true })
    if (!detector && !context) {
      const errorTimer = window.setTimeout(() => {
        setScannerSupported(false)
        setScanError("QR decoding is unavailable in this browser.")
      }, 0)
      return () => window.clearTimeout(errorTimer)
    }
    void (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: "environment" },
            width: { ideal: 1280 },
            height: { ideal: 720 },
          },
          audio: false,
        })
        if (stopped) {
          stream.getTracks().forEach((track) => track.stop())
          return
        }
        const video = videoRef.current
        if (!video) {
          stream.getTracks().forEach((track) => track.stop())
          setScannerSupported(false)
          setScanError(
            "Could not start the camera preview. Close and reopen the scanner."
          )
          return
        }
        video.srcObject = stream
        await video.play()
        if (stopped) return
        setScannerSupported(true)
        hintTimer = window.setTimeout(() => {
          setScanHint(
            "No QR code detected yet. Hold the whole code steady and upright, with good lighting and a sharp image."
          )
        }, 5000)
        const submitDetectedPayload = (payload: string) => {
          if (stopped || payloadDetectedRef.current || scanHandlingRef.current)
            return
          payloadDetectedRef.current = true
          scanHandlingRef.current = true
          if (hintTimer !== undefined) window.clearTimeout(hintTimer)
          setScanHint("")
          submitScanRef.current(payload)
        }
        const detect = () => {
          if (stopped) return
          try {
            if (!payloadDetectedRef.current && !scanHandlingRef.current) {
              if (detector && !nativePending) {
                try {
                  const nativeDetection = detector.detect(video)
                  nativePending = true
                  void nativeDetection
                    .then((codes) => {
                      if (codes[0]?.rawValue)
                        submitDetectedPayload(codes[0].rawValue)
                    })
                    .catch(() => undefined)
                    .finally(() => {
                      nativePending = false
                    })
                } catch {
                  detector = null
                }
              }
              if (
                context &&
                video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA &&
                video.videoWidth &&
                video.videoHeight
              ) {
                const scale = Math.min(1, 1280 / video.videoWidth)
                canvas.width = Math.round(video.videoWidth * scale)
                canvas.height = Math.round(video.videoHeight * scale)
                context.drawImage(video, 0, 0, canvas.width, canvas.height)
                const frame = context.getImageData(
                  0,
                  0,
                  canvas.width,
                  canvas.height
                )
                const payload = jsQR(frame.data, frame.width, frame.height, {
                  inversionAttempts: "attemptBoth",
                })?.data
                if (payload) submitDetectedPayload(payload)
              }
            }
          } catch {
            setScanError(
              "Could not read the QR code. Adjust the camera and try again."
            )
          }
          if (!stopped) timer = window.setTimeout(detect, 350)
        }
        detect()
      } catch {
        stream?.getTracks().forEach((track) => track.stop())
        setScannerSupported(false)
        setScanError(
          "Allow camera access to scan the coordinator's event QR code."
        )
      }
    })()
    const video = videoRef.current
    return () => {
      stopped = true
      if (timer !== undefined) window.clearTimeout(timer)
      if (hintTimer !== undefined) window.clearTimeout(hintTimer)
      stream?.getTracks().forEach((track) => track.stop())
      if (video) video.srcObject = null
    }
  }, [open])

  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (!readingQrImage) {
          if (next) onOpenChange(true)
          else closeScanner()
        }
      }}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup>
          <AlertDialogTitle>Scan attendance QR</AlertDialogTitle>
          <AlertDialogDescription>
            Scan the coordinator&apos;s check-in or check-out code to open that
            event day. You will confirm attendance on the event page.
          </AlertDialogDescription>
          {scannerSupported !== false && (
            <>
              <video
                ref={videoRef}
                className="max-h-72 w-full rounded-lg bg-black object-cover"
                playsInline
                muted
                aria-label="Camera view for scanning event attendance QR"
              />
              {scanHint && !scanError && (
                <p role="status" className="text-sm text-muted-foreground">
                  {scanHint}
                </p>
              )}
            </>
          )}
          <div className="space-y-2">
            <Label htmlFor="attendance-qr-image">Upload a QR image</Label>
            <Input
              id="attendance-qr-image"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              disabled={readingQrImage}
              onChange={(event) => {
                const file = event.currentTarget.files?.[0]
                event.currentTarget.value = ""
                void readQrImage(file)
              }}
            />
            <p className="text-xs text-muted-foreground">
              Select a clear PNG, JPEG, or WebP image. The image stays on your
              device.
            </p>
          </div>
          {readingQrImage && (
            <p role="status" className="text-sm text-muted-foreground">
              Reading QR image…
            </p>
          )}
          {(scannerSupported === false || scanError) && (
            <div className="space-y-2">
              <Label htmlFor="manual-attendance-qr">QR link or contents</Label>
              <Textarea
                id="manual-attendance-qr"
                value={manualQrPayload}
                onChange={(change) => setManualQrPayload(change.target.value)}
                placeholder="Paste the event attendance QR link or contents"
                rows={3}
              />
            </div>
          )}
          {scanError && (
            <p role="alert" className="text-sm text-destructive">
              {scanError}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <AlertDialogCancel
              render={
                <Button
                  type="button"
                  variant="outline"
                  disabled={readingQrImage}
                  onClick={closeScanner}
                />
              }
            >
              Cancel
            </AlertDialogCancel>
            {(scannerSupported === false || scanError) && (
              <Button
                disabled={readingQrImage || !manualQrPayload.trim()}
                onClick={() => {
                  scanHandlingRef.current = true
                  openAttendanceQr(manualQrPayload)
                }}
              >
                Open event
              </Button>
            )}
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
}

/** A button that opens a fresh scanner each time. */
export function ScanAttendanceButton({
  variant = "default",
  className,
}: {
  variant?: "default" | "outline"
  className?: string
}) {
  const [open, setOpen] = useState(false)
  const [session, setSession] = useState(0)
  return (
    <>
      <Button
        variant={variant}
        className={className}
        onClick={() => {
          setSession((current) => current + 1)
          setOpen(true)
        }}
      >
        <QrCode aria-hidden="true" /> Scan attendance QR
      </Button>
      {session > 0 && (
        <AttendanceQrScannerDialog
          key={session}
          open={open}
          onOpenChange={setOpen}
        />
      )}
    </>
  )
}

/** The check-in card shown on the dashboard and My participation. */
export function AttendanceCheckInCard({
  awaiting,
}: {
  /** Past event days still waiting for an attendance mark, when known. */
  awaiting?: number
}) {
  return (
    <section
      aria-labelledby="attendance-check-in-heading"
      data-season-ledge=""
      className="relative rounded-xl border bg-card p-5"
    >
      <BannerPattern variant="corner" />
      <div className="relative flex items-start gap-3">
        <span
          aria-hidden="true"
          className="flex size-9 shrink-0 items-center justify-center rounded-lg border bg-muted/50 text-muted-foreground"
        >
          <QrCode className="size-4" />
        </span>
        <div className="min-w-0">
          <h2
            id="attendance-check-in-heading"
            className="text-base font-semibold"
          >
            Event check-in
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            At the venue, scan the coordinator&apos;s QR code to check in or
            out. You must be registered for the event.
          </p>
        </div>
      </div>
      <ScanAttendanceButton className="relative mt-4 w-full" />
      {awaiting != null && awaiting > 0 && (
        <p className="relative mt-3 border-t pt-3 text-sm text-muted-foreground">
          {awaiting} past event {awaiting === 1 ? "day is" : "days are"} waiting
          for an attendance mark.
        </p>
      )}
    </section>
  )
}
