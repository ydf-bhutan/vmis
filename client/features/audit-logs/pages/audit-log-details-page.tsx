"use client"

import type { ReactNode } from "react"
import Link from "next/link"
import { useParams, useSearchParams } from "next/navigation"
import { ArrowLeft } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Separator } from "@/components/ui/separator"
import { AuditStatusBadge } from "@/features/audit-logs/components/audit-status-badge"
import { useQuery } from "@tanstack/react-query"
import { getAuditLog } from "@/features/audit-logs/api/audit-logs-api"
import {
  AuditLoading,
  AuditError,
} from "@/features/audit-logs/components/audit-query-state"
import {
  formatAuditTime,
  formatRecordedValue,
  safeAuditReturn,
} from "@/features/audit-logs/lib/audit-view"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="mb-1 text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm break-words">{children}</dd>
    </div>
  )
}

export function AuditLogDetailsPage() {
  const params = useParams<{ logId: string }>()
  const searchParams = useSearchParams()
  const query = useQuery({
    queryKey: ["audit-logs", "detail", params.logId],
    queryFn: () => getAuditLog(params.logId),
  })
  const log = query.data
  const changedFields = [
    ...new Set([
      ...Object.keys(log?.beforeData ?? {}),
      ...Object.keys(log?.afterData ?? {}),
    ]),
  ]

  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-10">
      <Button
        nativeButton={false}
        render={<Link href={safeAuditReturn(searchParams.get("returnTo"))} />}
        variant="outline"
        size="sm"
        className="mb-5 gap-2 bg-card"
      >
        <ArrowLeft className="size-3.5" />
        Back
      </Button>
      {query.isPending ? (
        <AuditLoading />
      ) : query.isError ? (
        <AuditError
          error={query.error}
          retry={() => void query.refetch()}
          busy={query.isFetching}
        />
      ) : !log ? (
        <div>
          <h1 className="text-xl font-semibold">Audit event not found</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            No audit record was found for this ID.
          </p>
        </div>
      ) : (
        <>
          <h1 className="text-lg font-semibold">Audit Event Details</h1>
          <p className="mt-1 mb-5 text-sm text-muted-foreground">
            Review the complete audit context and the recorded changes.
          </p>
          <section
            aria-label="Audit event details"
            className="space-y-6 rounded-lg border border-border bg-card p-4 sm:p-5"
          >
            <div>
              <h2 className="mb-4 text-sm font-medium text-muted-foreground">
                Execution Context
              </h2>
              <dl className="grid gap-5 sm:grid-cols-2">
                <Detail label="Timestamp">
                  <time dateTime={log.timestamp}>
                    {formatAuditTime(log.timestamp)}
                  </time>
                </Detail>
                <Detail label="System Status">
                  <AuditStatusBadge status={log.status} />
                </Detail>
                <Detail label="Action">{log.action}</Detail>
                <Detail label="Module">{log.module}</Detail>
              </dl>
            </div>
            <div>
              <h2 className="mb-3 text-sm font-medium text-primary-text">
                User Information
              </h2>
              <div className="rounded-lg border border-border p-3">
                <div className="flex flex-wrap justify-between gap-2 text-sm">
                  <span className="font-medium">{log.actor.name}</span>
                  <span className="break-all">{log.actor.email}</span>
                </div>
                <Separator className="my-3" />
                <dl className="grid gap-4 sm:grid-cols-2">
                  <Detail label="Role">{log.actor.role}</Detail>
                  <div className="sm:text-right">
                    <Detail label="School / Organization">
                      {log.actor.school}
                    </Detail>
                  </div>
                </dl>
              </div>
            </div>
            <div>
              <h2 className="mb-3 text-sm font-medium text-primary-text">
                Affected Record
              </h2>
              <dl className="grid gap-4 rounded-lg border border-border bg-background p-3 sm:grid-cols-2">
                <Detail label="Record ID">{log.target.id}</Detail>
                <div className="sm:text-right">
                  <Detail label="Target">{log.target.name}</Detail>
                </div>
                <Detail label="Record Type">{log.target.type}</Detail>
              </dl>
            </div>
            <div>
              <h2 className="mb-3 text-sm font-medium text-primary-text">
                Action Details
              </h2>
              <p className="rounded-lg border border-border bg-background p-3 text-sm leading-relaxed">
                {log.description}
              </p>
            </div>
            {changedFields.length > 0 && (
              <div>
                <h2 className="mb-3 text-sm font-medium text-primary-text">
                  Recorded Changes
                </h2>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Field</TableHead>
                      <TableHead>Before</TableHead>
                      <TableHead>After</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {changedFields.map((field) => (
                      <TableRow key={field}>
                        <TableCell>{field}</TableCell>
                        <TableCell className="max-w-xs break-words whitespace-pre-wrap">
                          {formatRecordedValue(log.beforeData?.[field])}
                        </TableCell>
                        <TableCell className="max-w-xs break-words whitespace-pre-wrap">
                          {formatRecordedValue(log.afterData?.[field])}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </section>
          <p className="mt-3 text-xs text-muted-foreground">
            This audit event cannot be edited. Times use your browser’s local
            timezone.
          </p>
        </>
      )}
    </main>
  )
}
