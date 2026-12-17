"use client"

import {
  useEffect,
  useId,
  useState,
  type FormEvent,
  type ReactNode,
} from "react"
import Image from "next/image"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useQuery } from "@tanstack/react-query"
import {
  CircleAlert,
  FileCheck2,
  FileSearch,
  LoaderCircle,
  SearchX,
  ShieldCheck,
  ShieldX,
  WifiOff,
} from "lucide-react"

import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Separator } from "@/components/ui/separator"
import { Skeleton } from "@/components/ui/skeleton"
import {
  getCertificatePicture,
  getCertificateVerification,
  type CertificateVerification,
} from "@/features/events/api/certificates-api"
import { CertificateFrame } from "@/features/events/components/certificate-frame"
import {
  checkCertificatePdf,
  tidyCertificateReference,
  type PdfCheck,
} from "@/features/events/lib/certificate-fingerprint"
import { ApiError } from "@/lib/api/http"

function VerifyShell({ children }: { children: ReactNode }) {
  return (
    <>
      <main className="light min-h-[70svh] bg-background text-foreground">
        <div className="mx-auto w-full max-w-3xl space-y-8 px-4 py-12 sm:py-16">
          <div className="flex items-center gap-3">
            <Image
              src="/images/brand/ydf-emblem.png"
              alt="Bhutan Youth Development Fund"
              width={48}
              height={48}
              className="size-12 object-contain"
            />
            <Image
              src="/images/brand/logo.png"
              alt="Young Volunteers In Action"
              width={48}
              height={48}
              className="size-12 object-contain"
            />
            <div className="leading-tight">
              <p className="text-sm text-muted-foreground">
                Bhutan Youth Development Fund
              </p>
              <p className="font-semibold">Young Volunteers In Action</p>
            </div>
          </div>
          {children}
        </div>
      </main>
    </>
  )
}

function LookupForm({ initial = "" }: { initial?: string }) {
  const router = useRouter()
  const id = useId()
  const [value, setValue] = useState(initial)
  const [error, setError] = useState("")

  function submit(event: FormEvent) {
    event.preventDefault()
    const reference = tidyCertificateReference(value)
    if (reference.length < 8) {
      setError("Enter the certificate ID printed below the QR code.")
      return
    }
    router.push(`/verify/${encodeURIComponent(reference)}`)
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-2">
      <Label htmlFor={id}>Certificate ID</Label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          id={id}
          value={value}
          autoComplete="off"
          autoCapitalize="characters"
          spellCheck={false}
          placeholder="YVIA-2026-XXXX-XXXX"
          aria-invalid={Boolean(error)}
          aria-describedby={`${id}-hint`}
          onChange={(event) => {
            setValue(event.target.value)
            setError("")
          }}
          className="font-mono sm:max-w-sm"
        />
        <Button type="submit">Check certificate</Button>
      </div>
      <p
        id={`${id}-hint`}
        className={
          error ? "text-sm text-destructive" : "text-sm text-muted-foreground"
        }
      >
        {error || "You can also scan the QR code on the certificate."}
      </p>
    </form>
  )
}

export function CertificateLookupPage() {
  return (
    <VerifyShell>
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
          Check a certificate
        </h1>
        <p className="text-muted-foreground">
          Confirm that a Young Volunteers In Action certificate is genuine and
          has not been revoked.
        </p>
      </div>
      <LookupForm />
    </VerifyShell>
  )
}

function formatDate(value: string, timeZone?: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone,
  }).format(new Date(value))
}

function eventDates(certificate: CertificateVerification) {
  if (!certificate.event_start) return null
  const zone = certificate.timezone_name || undefined
  const start = formatDate(certificate.event_start, zone)
  const end = certificate.event_end
    ? formatDate(certificate.event_end, zone)
    : start
  return start === end ? start : `${start} – ${end}`
}

function hoursText(value: number | string | null) {
  if (value === null) return null
  const hours = Number(value)
  if (!Number.isFinite(hours)) return null
  const text = Number.isInteger(hours) ? String(hours) : hours.toFixed(1)
  return `${text} verified ${hours === 1 ? "hour" : "hours"}`
}

const STATUS = {
  VALID: {
    icon: ShieldCheck,
    title: "Valid certificate",
    text: "This certificate was issued by Young Volunteers In Action and its details match our signed record.",
  },
  REVOKED: {
    icon: ShieldX,
    title: "Certificate revoked",
    text: "This certificate was issued but has since been withdrawn. It should not be accepted.",
  },
  INVALID: {
    icon: CircleAlert,
    title: "Could not be verified",
    text: "Our record for this certificate failed its integrity check. Please contact Young Volunteers In Action before relying on it.",
  },
} as const

export function CertificateVerificationPage({
  certificateId,
}: {
  certificateId: string
}) {
  const router = useRouter()
  const reference = tidyCertificateReference(decodeURIComponent(certificateId))
  const query = useQuery({
    queryKey: ["public-certificate-verification", reference],
    queryFn: ({ signal }) => getCertificateVerification(reference, signal),
    retry: (count, error) =>
      count < 2 && error instanceof ApiError && error.status === 0,
    staleTime: 0,
  })
  const certificate = query.data

  // Older links use the record's internal reference; show the readable ID.
  useEffect(() => {
    if (certificate && certificate.certificate_code !== reference)
      router.replace(`/verify/${certificate.certificate_code}`)
  }, [certificate, reference, router])

  const notFound = query.error instanceof ApiError && query.error.status === 404
  const limited = query.error instanceof ApiError && query.error.status === 429

  return (
    <VerifyShell>
      <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
        Certificate check
      </h1>
      {query.isPending ? (
        <div className="space-y-3" aria-label="Checking certificate">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-6 w-64" />
          <Skeleton className="h-6 w-48" />
        </div>
      ) : query.isError ? (
        <div className="space-y-6">
          <Alert variant={notFound ? "default" : "destructive"}>
            {notFound ? <SearchX /> : <WifiOff />}
            <AlertTitle>
              {notFound
                ? "No certificate with this ID"
                : limited
                  ? "Too many checks"
                  : "The check could not be completed"}
            </AlertTitle>
            <AlertDescription>
              {notFound
                ? "Check the ID for typing mistakes. Certificates that are still being prepared appear here a few minutes after they are issued."
                : limited
                  ? "Please wait a minute and try again."
                  : "We could not reach the verification service. This does not mean the certificate is fake. Try again shortly."}
            </AlertDescription>
          </Alert>
          {!notFound && !limited && (
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          )}
          <Separator />
          <LookupForm initial={notFound ? reference : ""} />
        </div>
      ) : certificate ? (
        <Result certificate={certificate} />
      ) : null}
    </VerifyShell>
  )
}

function Result({ certificate }: { certificate: CertificateVerification }) {
  const status = STATUS[certificate.status]
  const Icon = status.icon
  const dates = eventDates(certificate)
  const hours = hoursText(certificate.verified_hours)
  return (
    <div className="space-y-8">
      <Alert
        variant={certificate.status === "VALID" ? "default" : "destructive"}
      >
        <Icon />
        <AlertTitle>{status.title}</AlertTitle>
        <AlertDescription>
          {status.text}
          {certificate.status === "REVOKED" && certificate.revoked_at && (
            <> Revoked on {formatDate(certificate.revoked_at)}.</>
          )}
        </AlertDescription>
      </Alert>

      {certificate.status === "VALID" && (
        <CertificatePicture reference={certificate.certificate_code} />
      )}

      <dl className="grid gap-5 sm:grid-cols-2">
        <Fact label="Awarded to" wide>
          <span className="text-lg">{certificate.recipient_name}</span>
        </Fact>
        <Fact label="Certificate">{certificate.title}</Fact>
        <Fact label={certificate.kind === "BADGE" ? "Badge" : "Event"}>
          {certificate.badge_name ?? certificate.event_title ?? "—"}
        </Fact>
        {dates && <Fact label="Event date">{dates}</Fact>}
        {hours && <Fact label="Hours">{hours}</Fact>}
        <Fact label="Issued on">{formatDate(certificate.issued_at)}</Fact>
        <Fact label="Certificate ID">
          <span className="font-mono">{certificate.certificate_code}</span>
        </Fact>
        <Fact label="Issued by" wide>
          {certificate.issuer}
        </Fact>
        {certificate.signatories.length > 0 && (
          <Fact label="Signed by" wide>
            {certificate.signatories
              .map(({ name, title }) =>
                title.trim() ? `${name.trim()}, ${title.trim()}` : name.trim()
              )
              .join("; ")}
          </Fact>
        )}
      </dl>

      <Separator />
      <PdfChecker expected={certificate.pdf_sha256} />

      <Accordion>
        <AccordionItem value="technical">
          <AccordionTrigger>Technical details</AccordionTrigger>
          <AccordionContent>
            <dl className="grid gap-3 text-sm">
              <Fact label="Digital signature">
                {certificate.signature_valid ? "Valid" : "Not valid"} (
                {certificate.signature_algorithm})
              </Fact>
              <Fact label="Signing key">
                <span className="font-mono">{certificate.key_fingerprint}</span>
              </Fact>
              {certificate.pdf_sha256 && (
                <Fact label="PDF fingerprint (SHA-256)">
                  <span className="font-mono text-xs break-all">
                    {certificate.pdf_sha256}
                  </span>
                </Fact>
              )}
              <Fact label="Checked">
                {new Intl.DateTimeFormat("en-GB", {
                  dateStyle: "long",
                  timeStyle: "short",
                }).format(new Date(certificate.checked_at))}
              </Fact>
            </dl>
            <p className="mt-4 text-sm text-muted-foreground">
              The certificate&apos;s details are signed when it is issued, so
              any change to our record is detected. Volunteer ID numbers are
              never shown on this page.
            </p>
          </AccordionContent>
        </AccordionItem>
      </Accordion>

      <p className="text-sm text-muted-foreground">
        <Link href="/verify" className="underline underline-offset-4">
          Check another certificate
        </Link>
      </p>
    </div>
  )
}

function CertificatePicture({ reference }: { reference: string }) {
  const picture = useQuery({
    queryKey: ["public-certificate-picture", reference],
    queryFn: ({ signal }) => getCertificatePicture(reference, signal),
    retry: false,
    staleTime: 5 * 60_000,
  })
  // Older certificates have no signed design to draw; the details still show.
  if (picture.isError) return null
  return (
    <figure className="space-y-2">
      <CertificateFrame
        html={picture.data}
        title={`Certificate ${reference}`}
      />
      <figcaption className="text-sm text-muted-foreground">
        Drawn from our signed record. Signatures are not shown on this page.
      </figcaption>
    </figure>
  )
}

const PDF_RESULT: Record<PdfCheck, { title: string; text: string }> = {
  MATCH: {
    title: "This file is the original",
    text: "It is exactly the PDF that was issued, byte for byte.",
  },
  DIFFERENT: {
    title: "This file is not the issued PDF",
    text: "It may have been edited, printed and scanned, or saved again by another app. Compare its details with the record above.",
  },
  NOT_PDF: {
    title: "Choose a PDF file",
    text: "Select the certificate PDF you received, up to 10 MB.",
  },
  UNAVAILABLE: {
    title: "No file fingerprint for this certificate",
    text: "It was issued before PDF fingerprints were recorded. Compare its details with the record above.",
  },
}

function PdfChecker({ expected }: { expected: string | null }) {
  const id = useId()
  const [result, setResult] = useState<PdfCheck | null>(null)
  const [checking, setChecking] = useState(false)

  async function check(file: File | undefined) {
    if (!file) return
    setChecking(true)
    try {
      setResult(await checkCertificatePdf(file, expected))
    } finally {
      setChecking(false)
    }
  }

  return (
    <section className="space-y-3" aria-labelledby={`${id}-title`}>
      <div className="space-y-1">
        <h2 id={`${id}-title`} className="text-base font-semibold">
          Check a PDF file
        </h2>
        <p className="text-sm text-muted-foreground">
          Have the PDF? Confirm it is the original. The file is checked on this
          device and is not uploaded.
        </p>
      </div>
      <Button
        variant="outline"
        render={<label />}
        nativeButton={false}
        disabled={checking}
      >
        {checking ? (
          <LoaderCircle className="motion-safe:animate-spin" />
        ) : (
          <FileSearch />
        )}
        Choose PDF
        <input
          type="file"
          accept="application/pdf,.pdf"
          className="sr-only"
          onChange={(event) => {
            void check(event.target.files?.[0])
            event.target.value = ""
          }}
        />
      </Button>
      {result && (
        <Alert
          aria-live="polite"
          variant={
            result === "MATCH" || result === "UNAVAILABLE"
              ? "default"
              : "destructive"
          }
        >
          {result === "MATCH" ? <FileCheck2 /> : <CircleAlert />}
          <AlertTitle>{PDF_RESULT[result].title}</AlertTitle>
          <AlertDescription>{PDF_RESULT[result].text}</AlertDescription>
        </Alert>
      )}
    </section>
  )
}

function Fact({
  label,
  wide = false,
  children,
}: {
  label: string
  wide?: boolean
  children: ReactNode
}) {
  return (
    <div className={wide ? "sm:col-span-2" : undefined}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="font-medium [overflow-wrap:anywhere]">{children}</dd>
    </div>
  )
}
