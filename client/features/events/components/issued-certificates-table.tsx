"use client"

import { useState } from "react"
import Link from "next/link"
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { Award, Ban, EllipsisVertical, ExternalLink } from "lucide-react"
import { toast } from "sonner"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { SearchField } from "@/components/search-field"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Skeleton } from "@/components/ui/skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  Table,
  TableBody,
  TableCell,
  TableFrame,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import {
  getEventCertificates,
  getIssuedCertificates,
  issuedCertificateKeys,
  revokeCertificate,
  type CertificateKind,
  type IssuedCertificate,
} from "@/features/events/api/certificates-api"
import { Choice } from "@/features/locations/components/management-controls"
import { ReviewConfirmation } from "@/features/management/components/workflow-ui"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

const PAGE_SIZE = 10

function issuedDate(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(value))
}

/**
 * Issued certificates with revocation. Without an event it lists every
 * certificate (needs certificates.revoke); with one, that event's only.
 */
export function IssuedCertificatesTable({ eventId }: { eventId?: string }) {
  const user = useCurrentUser()
  const userId = user.data?.id ?? "signed-out"
  const queryClient = useQueryClient()
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState("all")
  const [kind, setKind] = useState("all")
  const [page, setPage] = useState(1)
  const [revoking, setRevoking] = useState<IssuedCertificate | null>(null)
  const debounced = useDebouncedSearch(search.trim())
  const filters = {
    page,
    page_size: PAGE_SIZE,
    search: debounced || undefined,
    status: status === "all" ? undefined : (status as "ISSUED" | "REVOKED"),
    kind: eventId || kind === "all" ? undefined : (kind as CertificateKind),
  }
  const query = useQuery({
    queryKey: issuedCertificateKeys.list(userId, eventId ?? "all", filters),
    queryFn: ({ signal }) =>
      eventId
        ? getEventCertificates(eventId, filters, signal)
        : getIssuedCertificates(filters, signal),
    enabled: Boolean(user.data?.id),
    placeholderData: keepPreviousData,
  })
  const revoke = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      revokeCertificate(id, reason),
    onSuccess: async () => {
      toast.success("Certificate revoked. The volunteer has been notified.")
      setRevoking(null)
      await queryClient.invalidateQueries({
        queryKey: issuedCertificateKeys.all(userId),
      })
    },
  })
  const hasFilters = Boolean(debounced) || status !== "all" || kind !== "all"
  const rows = query.data?.data ?? []
  const total = query.data?.meta.total_items ?? 0

  return (
    <div className="space-y-4">
      <ListToolbar
        primaryControl={
          <SearchField
            label="Search name or certificate ID"
            value={search}
            onChange={(value) => {
              setSearch(value)
              setPage(1)
            }}
          />
        }
        activeCount={(status !== "all" ? 1 : 0) + (kind !== "all" ? 1 : 0)}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        refreshLabel="Refresh certificates"
      >
        <Choice
          toolbar
          label="Status"
          value={status}
          onChange={(value) => {
            setStatus(value || "all")
            setPage(1)
          }}
          options={[
            { value: "all", label: "Any status" },
            { value: "ISSUED", label: "Valid" },
            { value: "REVOKED", label: "Revoked" },
          ]}
        />
        {!eventId && (
          <Choice
            toolbar
            label="Type"
            value={kind}
            onChange={(value) => {
              setKind(value || "all")
              setPage(1)
            }}
            options={[
              { value: "all", label: "Any type" },
              { value: "EVENT", label: "Event" },
              { value: "BADGE", label: "Badge" },
            ]}
          />
        )}
      </ListToolbar>

      {query.isPending ? (
        <div className="space-y-3" aria-label="Loading certificates">
          {Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-6 w-full" />
          ))}
        </div>
      ) : query.isError ? (
        <div className="flex flex-wrap items-center gap-3" role="alert">
          <p className="text-sm">Certificates could not be loaded.</p>
          <Button
            size="sm"
            variant="outline"
            onClick={() => void query.refetch()}
          >
            Retry
          </Button>
        </div>
      ) : rows.length === 0 ? (
        <ListEmptyState
          icon={Award}
          title="No certificates issued yet"
          description="Certificates appear here once they are issued."
          filtered={hasFilters}
          onReset={() => {
            setSearch("")
            setStatus("all")
            setKind("all")
            setPage(1)
          }}
        />
      ) : (
        <TableFrame>
          <Table responsive className="min-w-[900px] table-fixed text-sm">
            <TableHeader>
              <TableRow>
                <TableHead className="w-[22%]">Volunteer</TableHead>
                <TableHead>
                  {eventId ? "Certificate" : "Event or badge"}
                </TableHead>
                <TableHead className="w-48">Certificate ID</TableHead>
                <TableHead className="w-32">Issued</TableHead>
                <TableHead className="w-28">Status</TableHead>
                <TableHead className="w-20">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((row) => (
                <TableRow key={row.id}>
                  <TableCell mobile="title" className="truncate font-medium">
                    {row.recipient_name}
                  </TableCell>
                  <TableCell
                    mobileLabel={eventId ? "Certificate" : "Event or badge"}
                    className="truncate"
                  >
                    {eventId
                      ? row.title
                      : (row.badge_name ?? row.event_title ?? row.title)}
                  </TableCell>
                  <TableCell mobileLabel="Certificate ID" className="font-mono">
                    {row.certificate_code}
                  </TableCell>
                  <TableCell mobileLabel="Issued">
                    {issuedDate(row.issued_at)}
                  </TableCell>
                  <TableCell mobile="status">
                    <StatusBadge>
                      {row.status === "REVOKED"
                        ? "Revoked"
                        : row.pdf_ready
                          ? "Valid"
                          : "Preparing"}
                    </StatusBadge>
                  </TableCell>
                  <TableCell mobile="action">
                    <DropdownMenu>
                      <DropdownMenuTrigger
                        render={
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Actions for ${row.recipient_name}'s certificate`}
                          />
                        }
                      >
                        <EllipsisVertical className="size-4" />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem
                          render={
                            <Link
                              href={`/verify/${row.certificate_code}`}
                              target="_blank"
                              rel="noopener"
                            />
                          }
                        >
                          <ExternalLink className="size-4" />
                          Open verification page
                        </DropdownMenuItem>
                        {row.status === "ISSUED" && (
                          <DropdownMenuItem
                            className="text-destructive"
                            onClick={() => {
                              revoke.reset()
                              setRevoking(row)
                            }}
                          >
                            <Ban className="size-4" />
                            Revoke certificate
                          </DropdownMenuItem>
                        )}
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <DataTablePagination
            page={page}
            pageSize={PAGE_SIZE}
            totalItems={total}
            onPageChange={setPage}
          />
        </TableFrame>
      )}

      {revoking && (
        <ReviewConfirmation
          destructive
          reasonRequired
          title="Revoke this certificate?"
          description={`${revoking.recipient_name}'s certificate ${revoking.certificate_code} will show as revoked to anyone who checks it, and they will no longer be able to download it. This cannot be undone.`}
          commentLabel="Reason for revoking *"
          commentPlaceholder="For example, issued to the wrong volunteer"
          confirmLabel="Revoke certificate"
          pending={revoke.isPending}
          onCancel={() => setRevoking(null)}
          onConfirm={(reason) =>
            revoke.mutateAsync({ id: revoking.id, reason })
          }
        />
      )}
    </div>
  )
}
