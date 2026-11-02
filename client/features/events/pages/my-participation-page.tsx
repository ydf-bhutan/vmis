"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { Badge } from "@/components/ui/badge"
import { useDeferredValue, useEffect, useRef, useState } from "react"
import Link from "next/link"
import { useMutation, useQueries, useQueryClient } from "@tanstack/react-query"
import jsQR from "jsqr"
import {
  CalendarDays,
  Compass,
  MapPin,
  QrCode,
  Search,
  UsersRound,
} from "lucide-react"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  useMyEventParticipation,
  useMyEventParticipationFeed,
} from "@/features/events/hooks/use-events"
import {
  eventKeys,
  getEventAttachmentDownloadUrl,
  scanEventAttendance,
  type EventParticipationPeriod,
} from "@/features/events/api/events-api"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  eventDateParts,
  formatEventDate,
} from "@/features/events/lib/event-time"

type QrDetector = {
  detect: (source: HTMLVideoElement) => Promise<Array<{ rawValue: string }>>
}
type QrWindow = Window & {
  BarcodeDetector?: new (options: { formats: string[] }) => QrDetector
}

export function MyParticipationPage() {
  return (
    <PermissionGate permissions="activities.read">
      <MyParticipationContent />
    </PermissionGate>
  )
}

function MyParticipationContent() {
  const [period, setPeriod] = useState<EventParticipationPeriod>("ALL")
  const [search, setSearch] = useState("")
  const [scanOpen, setScanOpen] = useState(false)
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
  const loadMoreRef = useRef<HTMLDivElement>(null)
  const queryClient = useQueryClient()
  const currentUser = useCurrentUser()
  const query = useMyEventParticipationFeed(period, useDeferredValue(search))
  const summaryQuery = useMyEventParticipation("ALL", "", 1, 100)
  const events = query.data?.pages.flatMap((page) => page.data) ?? []
  const bannerQueries = useQueries({
    queries: events.map((event) => ({
      queryKey: [
        ...eventKeys.detail(event.event_id),
        "participation-banner",
        currentUser.data?.id ?? "signed-out",
        event.banner_image?.id,
      ],
      queryFn: async () =>
        (
          await getEventAttachmentDownloadUrl(
            event.event_id,
            event.banner_image!.id
          )
        ).download_url,
      enabled: Boolean(event.banner_image?.id && currentUser.data?.id),
    })),
  })
  const {
    hasNextPage,
    isFetching,
    isFetchingNextPage,
    isFetchNextPageError,
    fetchNextPage,
  } = query
  const summaryEvents = summaryQuery.data?.data ?? []
  const upcomingCount = summaryEvents.filter(
    (event) =>
      event.event_start_at && new Date(event.event_start_at) > new Date()
  ).length
  const awaitingAttendanceCount = summaryEvents.filter(
    (event) =>
      event.attendance_status === "NOT_MARKED" &&
      event.event_start_at &&
      new Date(event.event_start_at) <= new Date()
  ).length
  const closeScanner = () => {
    imageReadIdRef.current += 1
    setReadingQrImage(false)
    setScanOpen(false)
  }
  useEffect(() => {
    const sentinel = loadMoreRef.current
    if (!sentinel || !hasNextPage || isFetching || isFetchNextPageError) return
    if (!("IntersectionObserver" in window)) {
      void fetchNextPage()
      return
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) void fetchNextPage()
      },
      { rootMargin: "300px" }
    )
    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [hasNextPage, isFetching, isFetchNextPageError, fetchNextPage])
  const scanMutation = useMutation({
    mutationFn: scanEventAttendance,
    onSuccess: async (result) => {
      toast.success(
        result.action === "CHECK_IN"
          ? `Checked in to ${result.event_title}.`
          : `Checked out from ${result.event_title}.`
      )
      closeScanner()
      setManualQrPayload("")
      scanHandlingRef.current = false
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error: Error) => {
      scanHandlingRef.current = false
      // Keep the same QR from submitting repeatedly while it remains in view.
      payloadDetectedRef.current = true
      setScanError(
        error.message || "Could not record attendance from this QR code."
      )
    },
  })
  const submitAttendanceScan = scanMutation.mutate
  useEffect(() => {
    submitScanRef.current = (payload) => submitAttendanceScan(payload)
  }, [submitAttendanceScan])

  const readQrImage = async (file: File | undefined) => {
    if (!file || scanMutation.isPending) return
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
    if (!scanOpen) return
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
  }, [scanOpen])

  return (
    <main className="w-full min-w-0 p-5 sm:p-7 lg:p-8">
      <header className="mb-6">
        <PageTitle icon={Compass}>My participation</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage your event registrations and review your attendance.
        </p>
      </header>

      <section
        className="mb-5 grid gap-4 md:grid-cols-2 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(320px,2fr)]"
        aria-label="Participation summary"
      >
        <div className="rounded-xl border bg-card p-4">
          <div className="mb-3 flex size-9 items-center justify-center rounded-lg bg-orange-50 text-primary">
            <CalendarDays className="size-5" />
          </div>
          <p className="text-sm text-muted-foreground">Upcoming events</p>
          <p className="mt-2 text-2xl font-semibold">{upcomingCount}</p>
          <p className="mt-1 text-sm text-muted-foreground">
            Your registered events
          </p>
        </div>
        <div className="rounded-xl border bg-card p-4">
          <div className="mb-3 flex size-9 items-center justify-center rounded-lg bg-orange-50 text-primary">
            <UsersRound className="size-5" />
          </div>
          <p className="text-sm text-muted-foreground">
            Attendance awaiting mark
          </p>
          <p className="mt-2 text-2xl font-semibold">
            {awaitingAttendanceCount}
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
            Events that have already started
          </p>
        </div>
        <div className="rounded-xl border bg-gradient-to-br from-orange-50 via-amber-50 to-orange-100 p-4 sm:p-5">
          <h2 className="font-medium">On the day of your event</h2>
          <p className="mt-2 text-sm text-muted-foreground">
            Scan the coordinator&apos;s event QR code to record your check-in or
            check-out. You must be registered for the event.
          </p>
          <Button
            className="mt-3"
            onClick={() => {
              setScanError("")
              setScanHint("")
              setReadingQrImage(false)
              setScannerSupported(null)
              setScanOpen(true)
            }}
          >
            <QrCode className="mr-2 size-4" /> Scan attendance QR
          </Button>
        </div>
      </section>

      <Tabs
        value={period}
        onValueChange={(value) => {
          if (
            value === "ALL" ||
            value === "UPCOMING" ||
            value === "COMPLETED"
          ) {
            setPeriod(value)
          }
        }}
        className="mb-4"
      >
        <TabsList aria-label="Participation event filters">
          <TabsTrigger value="ALL">All</TabsTrigger>
          <TabsTrigger value="UPCOMING">Upcoming events</TabsTrigger>
          <TabsTrigger value="COMPLETED">Completed</TabsTrigger>
        </TabsList>
      </Tabs>

      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="relative w-full max-w-md">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(change) => {
              setSearch(change.target.value)
            }}
            placeholder="Search by name, location, or keyword"
            aria-label="Search participation events"
            className="pl-9"
          />
        </div>
      </div>

      {query.isError && !query.data ? (
        <div role="alert" className="rounded-xl border bg-card p-5">
          <p>{query.error.message || "Could not load your participation."}</p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => void query.refetch()}
          >
            Retry
          </Button>
        </div>
      ) : query.isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 12 }, (_, index) => (
            <Skeleton key={index} className="h-80 rounded-xl" />
          ))}
        </div>
      ) : events.length === 0 ? (
        <ListEmptyState
          icon={CalendarDays}
          title="No registered events yet"
          description="Events you register for will appear here."
          filtered={Boolean(search.trim() || period !== "ALL")}
          onReset={() => {
            setSearch("")
            setPeriod("ALL")
          }}
          createAction={
            <Button
              variant="outline"
              nativeButton={false}
              render={<Link href="/dashboard/volunteer-events" />}
            >
              Discover events
            </Button>
          }
        />
      ) : (
        <>
          <div className="grid items-stretch gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {events.map((event, eventIndex) => {
              const date = eventDateParts(
                event.event_start_at,
                event.timezone_name
              )
              const bannerUrl = bannerQueries[eventIndex]?.data
              const completed =
                event.event_status === "COMPLETED" ||
                event.event_status === "ARCHIVED"
              const spotsLeft =
                event.capacity === null
                  ? null
                  : Math.max(event.capacity - event.registered_count, 0)
              return (
                <article
                  key={event.event_id}
                  className="flex min-w-0 flex-col overflow-hidden rounded-xl border bg-card"
                >
                  <div className="relative h-36 overflow-hidden">
                    <div
                      role={bannerUrl ? "img" : undefined}
                      aria-label={
                        bannerUrl ? `${event.event_title} banner` : undefined
                      }
                      className={`absolute inset-0 ${bannerUrl ? "bg-cover bg-center" : "bg-gradient-to-br from-orange-50 via-amber-100 to-orange-200"}`}
                      style={
                        bannerUrl
                          ? {
                              backgroundImage: `linear-gradient(90deg, rgba(255,255,255,.94), rgba(255,255,255,.35)), url("${bannerUrl}")`,
                            }
                          : undefined
                      }
                    >
                      <div className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-r from-orange-600/70 via-orange-400/25 to-transparent [clip-path:polygon(0_20%,24%_42%,52%_100%,78%_35%,100%_0,100%_100%,0_100%)]" />
                    </div>
                    <div className="absolute top-3 left-3 flex size-11 flex-col items-center justify-center rounded-lg bg-background/90 text-center shadow-sm">
                      <span className="text-[10px] leading-none font-semibold uppercase">
                        {date.month}
                      </span>
                      <span className="text-lg leading-tight font-semibold">
                        {date.day}
                      </span>
                    </div>
                    <StatusBadge className="absolute top-3 right-3">
                      {completed ? "Completed" : "Registered"}
                    </StatusBadge>
                  </div>
                  <div className="flex flex-1 flex-col p-4">
                    <Badge variant="secondary" className="w-fit">
                      {event.event_type_name}
                    </Badge>
                    <h2 className="mt-3 text-lg font-semibold">
                      {event.event_title}
                    </h2>
                    {event.event_description && (
                      <div
                        className="mt-1 line-clamp-2 min-h-10 text-sm text-muted-foreground [&_*]:inline"
                        dangerouslySetInnerHTML={{
                          __html: event.event_description,
                        }}
                      />
                    )}
                    <div className="mt-4 grid gap-2 text-sm text-muted-foreground">
                      <p className="flex items-center gap-2">
                        <CalendarDays className="size-4 shrink-0" />
                        {formatEventDate(
                          event.event_start_at,
                          event.timezone_name
                        )}
                      </p>
                      <div className="flex items-start gap-2">
                        <MapPin className="size-4 shrink-0" />
                        {event.venue_name ? (
                          <div
                            className="line-clamp-2 min-w-0 [&_*]:inline"
                            dangerouslySetInnerHTML={{
                              __html: event.venue_name,
                            }}
                          />
                        ) : (
                          "Location to be announced"
                        )}
                      </div>
                      <p className="text-xs">
                        Attendance:{" "}
                        {event.attendance_review_required
                          ? "Pending coordinator review"
                          : event.attendance_status
                              .replaceAll("_", " ")
                              .toLowerCase()}
                      </p>
                    </div>
                    <div className="mt-4">
                      <div className="flex justify-between text-xs text-muted-foreground">
                        <span>{event.registered_count} registered</span>
                        <span>
                          {spotsLeft === null
                            ? "No capacity limit"
                            : `${spotsLeft} spots left`}
                        </span>
                      </div>
                      {event.capacity !== null && (
                        <div
                          className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted"
                          role="img"
                          aria-label={`${event.registered_count} of ${event.capacity} spots filled`}
                        >
                          <div
                            className="h-full rounded-full bg-primary"
                            style={{
                              width: `${Math.min((event.registered_count / event.capacity) * 100, 100)}%`,
                            }}
                          />
                        </div>
                      )}
                    </div>
                    <div className="mt-auto grid gap-2 pt-4">
                      <Button
                        variant="outline"
                        nativeButton={false}
                        render={
                          <Link
                            href={`/dashboard/volunteer-events/${event.event_id}`}
                          />
                        }
                      >
                        View details
                      </Button>
                      {completed &&
                        event.attendance_status === "PRESENT" &&
                        !event.feedback && (
                          <Button
                            nativeButton={false}
                            render={
                              <Link
                                href={`/dashboard/volunteer-events/${event.event_id}#participation-feedback`}
                              />
                            }
                          >
                            Give feedback
                          </Button>
                        )}
                    </div>
                  </div>
                </article>
              )
            })}
          </div>
          {hasNextPage && (
            <div ref={loadMoreRef} aria-hidden="true" className="h-px" />
          )}
          {isFetchingNextPage && (
            <p
              role="status"
              className="mt-4 text-center text-sm text-muted-foreground"
            >
              Loading more events…
            </p>
          )}
          {isFetchNextPageError && (
            <div role="alert" className="mt-4 text-center text-sm">
              <p>Could not load more events.</p>
              <Button
                variant="outline"
                className="mt-2"
                onClick={() => void fetchNextPage()}
              >
                Retry
              </Button>
            </div>
          )}
        </>
      )}
      <AlertDialog
        open={scanOpen}
        onOpenChange={(open) => {
          if (!scanMutation.isPending) {
            if (open) setScanOpen(true)
            else closeScanner()
          }
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Scan attendance QR</AlertDialogTitle>
            <AlertDialogDescription>
              Point your camera at the coordinator&apos;s event check-in or
              check-out QR code.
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
                {scanHint && !scanError && !scanMutation.isPending && (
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
                disabled={readingQrImage || scanMutation.isPending}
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
                <Label htmlFor="manual-attendance-qr">QR contents</Label>
                <Textarea
                  id="manual-attendance-qr"
                  value={manualQrPayload}
                  onChange={(change) => setManualQrPayload(change.target.value)}
                  placeholder='Paste the QR text, for example {"type":"VMIS_EVENT_ATTENDANCE",...}'
                  rows={3}
                />
              </div>
            )}
            {scanError && (
              <p role="alert" className="text-sm text-destructive">
                {scanError}
              </p>
            )}
            {scanMutation.isPending && (
              <p className="text-sm text-muted-foreground">
                Recording attendance…
              </p>
            )}
            <div className="flex justify-end gap-2">
              <AlertDialogCancel
                render={
                  <Button
                    type="button"
                    variant="outline"
                    disabled={scanMutation.isPending}
                    onClick={closeScanner}
                  />
                }
              >
                Cancel
              </AlertDialogCancel>
              {(scannerSupported === false || scanError) && (
                <Button
                  disabled={scanMutation.isPending || !manualQrPayload.trim()}
                  onClick={() => {
                    scanHandlingRef.current = true
                    scanMutation.mutate(manualQrPayload.trim())
                  }}
                >
                  Submit QR
                </Button>
              )}
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
