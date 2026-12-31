"use client"

import { useRef, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { MailCheck, MailX, RotateCcw } from "lucide-react"
import { toast } from "sonner"

import { EmptyState } from "@/components/empty-state"
import { SettingsSection } from "@/components/settings"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  Table,
  TableBody,
  TableCell,
  TableFrame,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { QueryState } from "@/features/management/components/workflow-ui"
import { formatDate, managementError } from "@/features/management/lib/workflow"
import { Can } from "@/features/permissions/components/can"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

import {
  listFailedEmails,
  retryEmail,
  type EmailJob,
} from "../api/email-settings-api"

const pageSize = 10

export function FailedEmails() {
  const userId = useCurrentUser().data?.id
  const client = useQueryClient()
  const region = useRef<HTMLDivElement>(null)
  const [page, setPage] = useState(1)
  const query = useQuery({
    queryKey: ["email-delivery", userId, "failed", page],
    queryFn: ({ signal }) => listFailedEmails(page, pageSize, signal),
    enabled: Boolean(userId),
    refetchInterval: 30_000,
  })
  const total = query.data?.meta.total_items ?? 0
  const lastPage = Math.max(1, Math.ceil(total / pageSize))
  // Retrying the only email on the last page empties it.
  if (query.data && page > lastPage) setPage(lastPage)

  const retry = useMutation({
    mutationFn: (email: EmailJob) => retryEmail(email.id),
    onSuccess(_, email) {
      toast.success(
        `Email to ${email.recipient_name ?? email.recipient_email} is waiting to be sent again`
      )
      // Its row is about to disappear, so keep the keyboard position here.
      region.current?.focus()
    },
    onError: (error) => toast.error(managementError(error)),
    onSettled: () =>
      client.invalidateQueries({ queryKey: ["email-delivery", userId] }),
  })

  return (
    <SettingsSection
      title="Failed emails"
      icon={MailX}
      description="VMIS has stopped trying to send these. Fix the problem, then retry. Emails that are no longer needed, such as expired codes, are not sent again."
    >
      <div
        ref={region}
        tabIndex={-1}
        role="group"
        aria-label="Failed emails list"
        className="p-4 outline-none @lg:p-5"
      >
        <QueryState
          loading={query.isPending}
          error={query.data ? undefined : query.error}
          retry={() => void query.refetch()}
        >
          {total === 0 ? (
            <EmptyState
              icon={MailCheck}
              title="No failed emails"
              description="Emails that cannot be sent will be listed here."
              className="py-8 sm:py-8"
            />
          ) : (
            <TableFrame>
              <Table responsive>
                <TableHeader>
                  <TableRow>
                    <TableHead>Person</TableHead>
                    <TableHead>Email</TableHead>
                    <TableHead>Problem</TableHead>
                    <TableHead>Failed</TableHead>
                    <Can permission="emails.manage">
                      <TableHead>
                        <span className="sr-only">Action</span>
                      </TableHead>
                    </Can>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {query.data?.data.map((email) => {
                    const person = email.recipient_name ?? email.recipient_email
                    return (
                      <TableRow key={email.id}>
                        <TableCell
                          mobile="title"
                          className="[overflow-wrap:anywhere]"
                        >
                          {person}
                          {email.recipient_name && (
                            <span className="block text-xs font-normal text-muted-foreground">
                              {email.recipient_email}
                            </span>
                          )}
                        </TableCell>
                        <TableCell mobileLabel="Email">
                          {email.description}
                        </TableCell>
                        <TableCell mobile="wide" mobileLabel="Problem">
                          {email.problem}
                        </TableCell>
                        <TableCell mobileLabel="Failed">
                          {formatDate(email.updated_at)}
                        </TableCell>
                        <Can permission="emails.manage">
                          <TableCell mobile="action">
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              aria-label={`Retry ${email.description.toLowerCase()} for ${person}`}
                              disabled={
                                retry.isPending &&
                                retry.variables.id === email.id
                              }
                              focusableWhenDisabled
                              onClick={() => retry.mutate(email)}
                            >
                              <RotateCcw />
                              Retry
                            </Button>
                          </TableCell>
                        </Can>
                      </TableRow>
                    )
                  })}
                </TableBody>
              </Table>
              {total > pageSize && (
                <DataTablePagination
                  page={page}
                  pageSize={pageSize}
                  totalItems={total}
                  onPageChange={setPage}
                />
              )}
            </TableFrame>
          )}
        </QueryState>
      </div>
    </SettingsSection>
  )
}
