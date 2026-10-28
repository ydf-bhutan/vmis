"use client"

import type { ReactNode } from "react"
import Link from "next/link"
import { useParams } from "next/navigation"
import { useQuery } from "@tanstack/react-query"
import { ArrowLeft, FileClock } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { auditQueryKeys, getAuditLog } from "../api/audit-logs-api"

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="mb-1 text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm [overflow-wrap:anywhere] break-words">
        {children}
      </dd>
    </div>
  )
}

export function AuditLogDetailsPage() {
  const { logId } = useParams<{ logId: string }>()
  const access = usePermissions()
  const allowed = access.can("audit_logs.read")
  const query = useQuery({
    queryKey: auditQueryKeys.detail(logId),
    queryFn: ({ signal }) => getAuditLog(logId, signal),
    enabled: allowed,
  })
  const log = query.data
  const reason = log?.changes?.reason

  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-10">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/audit-logs" />}
        variant="outline"
        size="sm"
        className="mb-5 gap-2"
      >
        <ArrowLeft className="size-3.5" />
        Back to audit logs
      </Button>
      {access.isLoading ? (
        <p role="status">Checking access…</p>
      ) : !allowed ? (
        <p role="alert">You need permission to view audit logs.</p>
      ) : query.isPending ? (
        <p role="status">Loading audit event…</p>
      ) : query.isError ? (
        <div>
          <p role="alert" className="text-sm text-destructive">
            {query.error.message}
          </p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => void query.refetch()}
          >
            Retry
          </Button>
        </div>
      ) : log ? (
        <>
          <PageTitle icon={FileClock}>Audit Event Details</PageTitle>
          <p className="mt-1 mb-5 text-sm text-muted-foreground">
            This recorded event remains available after the affected account is
            deleted.
          </p>
          <section
            aria-label="Audit event details"
            className="space-y-6 rounded-lg border border-border bg-card p-4 sm:p-5"
          >
            <dl className="grid gap-5 sm:grid-cols-2">
              <Detail label="Timestamp">
                <time dateTime={log.timestamp}>
                  {new Date(log.timestamp).toLocaleString()}
                </time>
              </Detail>
              <Detail label="Action">{log.action}</Detail>
              <Detail label="Administrator / Actor">
                {log.actor.name}
                {log.actor.email ? (
                  <p className="mt-1 text-muted-foreground">
                    {log.actor.email}
                  </p>
                ) : null}
              </Detail>
              <Detail label="Affected record">
                {log.target.name}
                {log.target.email ? (
                  <p className="mt-1 text-muted-foreground">
                    {log.target.email}
                  </p>
                ) : null}
              </Detail>
              <Detail label="Record ID">{log.target.id}</Detail>
              <Detail label="Record type">{log.target.type}</Detail>
            </dl>
            {typeof reason === "string" ? (
              <div className="rounded-lg border border-border bg-background p-4">
                <h2 className="mb-2 font-medium">
                  {log.action === "DELETED" ? "Deletion reason" : "Reason"}
                </h2>
                <p className="text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
                  {reason}
                </p>
              </div>
            ) : null}
            <div>
              <h2 className="mb-3 text-sm font-medium">Recorded changes</h2>
              <dl className="space-y-4">
                {Object.entries(log.changes ?? {})
                  .filter(([key]) => key !== "reason")
                  .map(([key, value]) => (
                    <Detail key={key} label={key.replaceAll("_", " ")}>
                      {typeof value === "string"
                        ? value
                        : JSON.stringify(value)}
                    </Detail>
                  ))}
              </dl>
              {!Object.keys(log.changes ?? {}).length ? (
                <p className="text-sm text-muted-foreground">
                  No additional changes were recorded.
                </p>
              ) : null}
            </div>
          </section>
          <p className="mt-3 text-xs text-muted-foreground">
            Audit events are read-only.
          </p>
        </>
      ) : null}
    </main>
  )
}
