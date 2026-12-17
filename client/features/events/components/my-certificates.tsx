"use client"

import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Award, Download, Eye } from "lucide-react"
import { ProfileSection } from "@/components/profile-section"
import { Button, buttonVariants } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import {
  getMyCertificates,
  previewOwnedCertificate,
  type OwnedCertificate,
} from "../api/certificates-api"
import { formatEventDate } from "../lib/event-time"

const PAGE_SIZE = 8

function certificateSubject(certificate: OwnedCertificate) {
  return (
    (certificate.kind === "BADGE"
      ? certificate.badge_name
      : certificate.event_title) || certificate.title
  )
}

export function MyCertificates({ accountId }: { accountId: string }) {
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<OwnedCertificate | null>(null)
  const query = useQuery({
    queryKey: ["my-certificates", accountId, page],
    queryFn: ({ signal }) => getMyCertificates(page, PAGE_SIZE, signal),
  })
  const certificates = query.data?.data ?? []
  const total = query.data?.meta.total_items ?? 0

  return (
    <ProfileSection title="My certificates" icon={Award}>
      {query.isPending ? (
        <div
          role="status"
          aria-label="Loading certificates"
          className="space-y-2"
        >
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-full" />
        </div>
      ) : query.isError ? (
        <div className="flex flex-wrap items-center gap-3" role="alert">
          <p className="text-sm text-muted-foreground">
            Your certificates could not be loaded.
          </p>
          <Button variant="outline" onClick={() => void query.refetch()}>
            Try again
          </Button>
        </div>
      ) : certificates.length === 0 ? (
        <div className="space-y-3">
          <p className="text-sm text-muted-foreground">
            {total > 0
              ? "There are no certificates on this page."
              : "Your event and badge certificates will appear here once they’re ready."}
          </p>
          {page > 1 && (
            <Button variant="outline" onClick={() => setPage(1)}>
              Back to first page
            </Button>
          )}
        </div>
      ) : (
        <>
          <ul className="divide-y">
            {certificates.map((certificate) => (
              <li
                key={certificate.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div className="min-w-0 flex-1 basis-40 space-y-1">
                  <p className="text-sm font-medium wrap-anywhere">
                    {certificateSubject(certificate)}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {certificate.kind === "BADGE"
                      ? "Badge certificate"
                      : "Event certificate"}
                    {" · Issued "}
                    {formatEventDate(certificate.issued_at, "Asia/Thimphu", {
                      dateStyle: "medium",
                    })}
                  </p>
                </div>
                <Button
                  variant="outline"
                  aria-label={`View certificate for ${certificateSubject(certificate)}`}
                  onClick={() => setSelected(certificate)}
                >
                  <Eye aria-hidden="true" /> View certificate
                </Button>
              </li>
            ))}
          </ul>
          {total > PAGE_SIZE && (
            <div className="mt-3">
              <DataTablePagination
                page={page}
                pageSize={PAGE_SIZE}
                totalItems={total}
                onPageChange={setPage}
              />
            </div>
          )}
        </>
      )}
      {selected && (
        <CertificatePreview
          key={selected.id}
          certificate={selected}
          onClose={() => setSelected(null)}
        />
      )}
    </ProfileSection>
  )
}

function CertificatePreview({
  certificate,
  onClose,
}: {
  certificate: OwnedCertificate
  onClose: () => void
}) {
  const [preview, setPreview] = useState<
    { url: string } | { error: string } | null
  >(null)
  const [attempt, setAttempt] = useState(0)
  const certificateId = certificate.id

  useEffect(() => {
    const controller = new AbortController()
    let url: string | undefined
    void previewOwnedCertificate(certificateId, controller.signal).then(
      (pdf) => {
        if (controller.signal.aborted) return
        url = URL.createObjectURL(pdf)
        setPreview({ url })
      },
      (error: Error) => {
        if (!controller.signal.aborted) setPreview({ error: error.message })
      }
    )
    return () => {
      controller.abort()
      if (url) URL.revokeObjectURL(url)
    }
  }, [certificateId, attempt])

  const url = preview && "url" in preview ? preview.url : null

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose()
      }}
    >
      <DialogContent className="flex max-h-[calc(100svh-2rem)] w-[min(96vw,1100px)] max-w-none min-w-0 flex-col gap-0 overflow-hidden p-0 sm:max-w-none">
        <DialogHeader className="shrink-0 border-b p-4 pr-12">
          <DialogTitle>{certificateSubject(certificate)}</DialogTitle>
          <DialogDescription>
            Certificate ID {certificate.certificate_code}
          </DialogDescription>
        </DialogHeader>
        {url ? (
          <>
            <iframe
              title="Certificate PDF preview"
              src={url}
              className="h-[min(65svh,720px)] w-full border-0 bg-muted"
            />
            <div className="flex shrink-0 justify-end border-t p-4">
              <a
                className={buttonVariants()}
                href={url}
                download={`Certificate-${certificate.certificate_code}.pdf`}
              >
                <Download aria-hidden="true" /> Download PDF
              </a>
            </div>
          </>
        ) : preview && "error" in preview ? (
          <div role="alert" className="space-y-3 p-4">
            <p className="text-sm">{preview.error}</p>
            <Button
              variant="outline"
              onClick={() => {
                setPreview(null)
                setAttempt((value) => value + 1)
              }}
            >
              Try again
            </Button>
          </div>
        ) : (
          <div role="status" className="p-4 text-sm text-muted-foreground">
            Loading certificate…
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}
