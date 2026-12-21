"use client"

import { useId, type ReactNode } from "react"
import Link from "next/link"
import { useParams } from "next/navigation"
import { useQuery } from "@tanstack/react-query"
import { ArrowLeft, ArrowUpRight, Clock3, FileClock } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { getAuditLog, type RecordedAuditLog } from "../api/audit-logs-api"
import { formatAuditLabel } from "../lib/format-audit-label"

const utcTime = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "medium",
  timeZone: "UTC",
})
const nilId = "00000000-0000-0000-0000-000000000000"

function Detail({ label, children }: { label: string; children?: ReactNode }) {
  return (
    <div className="min-w-0 space-y-0.5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm wrap-anywhere">{children ?? "Unavailable"}</dd>
    </div>
  )
}

function Identifier({ value }: { value?: string | null }) {
  return value ? (
    <span className="font-mono text-xs wrap-anywhere">{value}</span>
  ) : (
    "Unavailable"
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  const headingId = useId()
  return (
    <section aria-labelledby={headingId} className="min-w-0 space-y-3">
      <h2 id={headingId} className="text-sm font-semibold">
        {title}
      </h2>
      {children}
    </section>
  )
}

function nameForActor(actor: RecordedAuditLog["actor"]) {
  return actor.type === "unknown" ? "Unknown actor" : actor.name
}

function IdentityDetails({ log }: { log: RecordedAuditLog }) {
  const { actor, target, entity_id: entityId, entity_type: entityType } = log
  const targetIsAccount = ["user", "user_account"].includes(entityType)
  return (
    <div className="grid gap-4 sm:grid-cols-2 sm:gap-0">
      <Section title="Actor">
        <div className="space-y-3 sm:pr-5">
          <div className="min-w-0">
            <p className="font-medium wrap-anywhere">{nameForActor(actor)}</p>
            {actor.type !== "unknown" && actor.email && (
              <p className="text-sm wrap-anywhere text-muted-foreground">
                {actor.email}
              </p>
            )}
          </div>
          {actor.type !== "unknown" && (
            <dl className="space-y-2.5">
              {actor.type === "user" && !actor.email && (
                <Detail label="Account email" />
              )}
              <Detail label="Actor type">
                <span className="capitalize">{actor.type}</span>
              </Detail>
              {(actor.id || actor.type === "user") && (
                <Detail label="User ID">
                  <Identifier value={actor.id} />
                </Detail>
              )}
              {actor.roles.length > 0 && (
                <Detail label="Roles">{actor.roles.join(", ")}</Detail>
              )}
            </dl>
          )}
        </div>
      </Section>
      <div className="min-w-0 border-t pt-4 sm:border-t-0 sm:border-l sm:pt-0 sm:pl-5">
        <Section title="Target">
          <div className="min-w-0">
            <p className="font-medium wrap-anywhere">
              {target.name === "Unavailable" ? (
                <span className="capitalize">
                  {formatAuditLabel(entityType)}
                </span>
              ) : (
                target.name
              )}
            </p>
            {target.name !== "Unavailable" && (
              <p className="text-sm text-muted-foreground capitalize">
                {formatAuditLabel(entityType)}
              </p>
            )}
            {target.email && (
              <p className="text-sm wrap-anywhere text-muted-foreground">
                {target.email}
              </p>
            )}
          </div>
          <dl className="space-y-2.5">
            {target.name === "Unavailable" && <Detail label="Recorded name" />}
            {targetIsAccount && !target.email && (
              <Detail label="Account email" />
            )}
            {entityId !== nilId && (
              <Detail label="Record ID">
                <Identifier value={entityId} />
              </Detail>
            )}
            {target.source_unavailable && (
              <Detail label="Original record">Unavailable</Detail>
            )}
            {Object.entries(target.scope).map(([key, value]) => (
              <Detail key={key} label={formatAuditLabel(key)}>
                {value}
              </Detail>
            ))}
          </dl>
          {target.live_user_url && (
            <Button
              nativeButton={false}
              render={<Link href={target.live_user_url} />}
              variant="outline"
              size="sm"
            >
              Open user account <ArrowUpRight aria-hidden="true" />
            </Button>
          )}
        </Section>
      </div>
    </div>
  )
}

function asSnapshot(value: unknown): Record<string, unknown> | undefined {
  if (value && typeof value === "object" && !Array.isArray(value)) {
    return value as Record<string, unknown>
  }
  return undefined
}

function changeValue(value: unknown): string {
  if (value === undefined) return "Unavailable"
  if (value === null) return "None"
  if (Array.isArray(value))
    return value.length ? value.map(changeValue).join(", ") : "None"
  if (typeof value === "boolean") return value ? "Yes" : "No"
  return typeof value === "object" ? JSON.stringify(value) : String(value)
}

function RecordedChanges({
  changes,
}: {
  changes: RecordedAuditLog["changes"]
}) {
  const before = asSnapshot(changes.before)
  const after = asSnapshot(changes.after)
  const fields = [
    ...new Set([...Object.keys(before ?? {}), ...Object.keys(after ?? {})]),
  ]
  const notes = Object.entries(changes).filter(
    ([key]) => fields.length === 0 || (key !== "before" && key !== "after")
  )

  return (
    <Section title="Recorded changes">
      {fields.length > 0 && (
        <Table responsive className="w-full table-fixed">
          <TableHeader>
            <TableRow>
              <TableHead>Field</TableHead>
              <TableHead>Before</TableHead>
              <TableHead>After</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {fields.map((field) => (
              <TableRow key={field}>
                <TableCell
                  mobile="title"
                  className="font-medium wrap-anywhere whitespace-normal"
                >
                  {formatAuditLabel(field)}
                </TableCell>
                <TableCell
                  mobile="wide"
                  mobileLabel="Before"
                  className="wrap-anywhere whitespace-normal"
                >
                  {changeValue(
                    changes.before === null ? null : before?.[field]
                  )}
                </TableCell>
                <TableCell
                  mobile="wide"
                  mobileLabel="After"
                  className="wrap-anywhere whitespace-normal"
                >
                  {changeValue(changes.after === null ? null : after?.[field])}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      {notes.length > 0 && (
        <dl className="grid gap-3 sm:grid-cols-2">
          {notes.map(([key, value]) => (
            <Detail key={key} label={formatAuditLabel(key)}>
              {changeValue(value)}
            </Detail>
          ))}
        </dl>
      )}
      {!fields.length && !notes.length && (
        <p className="text-sm text-muted-foreground">
          No changes recorded for this event.
        </p>
      )}
    </Section>
  )
}

export function AuditLogDetailsPage() {
  const { logId } = useParams<{ logId: string }>()
  const access = usePermissions()
  const userId = useCurrentUser().data?.id
  const allowed = access.can("audit_logs.read")
  const query = useQuery({
    queryKey: ["audit-logs", userId, "detail", logId],
    queryFn: ({ signal }) => getAuditLog(logId, signal),
    enabled: allowed && Boolean(userId),
  })
  const log = query.data

  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 space-y-4 p-5 sm:p-7 lg:p-8">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/audit-logs" />}
        variant="outline"
        size="sm"
      >
        <ArrowLeft aria-hidden="true" /> Back to audit logs
      </Button>
      <PageTitle icon={FileClock}>Audit Event Details</PageTitle>
      {access.isLoading ? (
        <p role="status" className="text-sm text-muted-foreground">
          Checking access…
        </p>
      ) : !allowed ? (
        <p role="alert" className="text-sm">
          You need permission to view audit logs.
        </p>
      ) : query.isPending ? (
        <p role="status" className="text-sm text-muted-foreground">
          Loading audit event…
        </p>
      ) : query.isError ? (
        <div className="space-y-3">
          <p role="alert" className="text-sm text-destructive">
            {query.error.message}
          </p>
          <Button variant="outline" onClick={() => void query.refetch()}>
            Retry
          </Button>
        </div>
      ) : (
        log && (
          <article
            aria-label="Recorded audit event"
            className="divide-y rounded-lg border bg-card"
          >
            <div className="space-y-2 px-4 py-4 sm:px-5">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
                <h2 className="min-w-0 font-semibold wrap-anywhere">
                  {formatAuditLabel(log.action)}
                </h2>
                <StatusBadge className="capitalize">{log.outcome}</StatusBadge>
              </div>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-muted-foreground">
                <span className="inline-flex items-center gap-1.5">
                  <Clock3 aria-hidden="true" className="size-4 shrink-0" />
                  <time dateTime={log.created_at} className="tabular-nums">
                    {utcTime.format(new Date(log.created_at))} UTC
                  </time>
                </span>
                {log.reason_code && (
                  <span className="wrap-anywhere">
                    Reason code{" "}
                    <span className="font-mono text-xs text-foreground">
                      {log.reason_code}
                    </span>
                  </span>
                )}
              </div>
            </div>
            <div className="space-y-4 px-4 py-4 sm:px-5">
              <IdentityDetails log={log} />
              <p className="text-xs text-muted-foreground">
                Identities shown were captured at the time of the event.
              </p>
            </div>
            <div className="px-4 py-4 sm:px-5">
              <RecordedChanges changes={log.changes ?? {}} />
            </div>
            <div className="px-4 py-4 sm:px-5">
              <Section title="Correlation">
                <dl className="grid gap-3 sm:grid-cols-2">
                  <Detail label="Event ID">
                    <Identifier value={log.id} />
                  </Detail>
                  <Detail label="Request or job ID">
                    <Identifier value={log.correlation_id} />
                  </Detail>
                </dl>
              </Section>
            </div>
          </article>
        )
      )}
    </main>
  )
}
