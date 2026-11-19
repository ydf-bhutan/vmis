"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { Badge } from "@/components/ui/badge"
import Link from "next/link"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { ActionMenu } from "@/features/management/components/workflow-ui"
import { workflowLabel } from "@/features/management/lib/workflow"
import type { OrganizationRequest } from "@/features/organization-requests/types/organization-request"
import {
  membershipLabel,
  organizationDate,
  type OwnMembership,
  type OwnOrganizationEntry,
} from "../api/owner-api"
import { Button } from "@/components/ui/button"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"

type Paging = {
  page: number
  totalItems: number
  onPageChange: (page: number) => void
}

export function OwnOrganizationsTable({
  rows,
  hrefFor,
  onOpen,
  onAction,
  editable,
  ...paging
}: Paging & {
  rows: OwnOrganizationEntry[]
  hrefFor: (id: string) => string
  onOpen: (id: string) => void
  onAction: (row: OwnMembership, action: "leave" | "make-primary") => void
  editable: boolean
}) {
  return (
    <div className="min-w-0 overflow-x-auto rounded-lg border bg-card">
      <Table
        aria-label="My Organizations / Institutions"
        className="min-w-[700px]"
      >
        <TableHeader>
          <TableRow>
            <TableHead>Organization / Institution</TableHead>
            <TableHead>Relationship</TableHead>
            <TableHead>Membership status</TableHead>
            <TableHead>Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((entry) => {
            const row = entry.membership
            const actions = row
              ? [
                  { label: "View membership", run: () => onOpen(row.id) },
                  ...(editable && row.status === "ACTIVE" && !row.is_primary
                    ? [
                        {
                          label: "Make primary",
                          run: () => onAction(row, "make-primary" as const),
                        },
                      ]
                    : []),
                  ...(editable &&
                  ["ACTIVE", "PENDING", "REVISION_REQUIRED"].includes(
                    row.status
                  )
                    ? [
                        {
                          label:
                            row.status === "ACTIVE"
                              ? "Leave organization / institution"
                              : "Withdraw request",
                          run: () => onAction(row, "leave" as const),
                          destructive: true,
                        },
                      ]
                    : []),
                ]
              : []
            return (
              <TableRow key={entry.organization_id}>
                <TableCell className="font-medium">
                  <div className="flex min-w-0 items-center gap-3">
                    <OrganizationLogo
                      fileId={entry.logo_file_id}
                      path={`/api/v1/organizations/${encodeURIComponent(entry.organization_id)}/logo-url`}
                      className="size-9 shrink-0"
                      decorative
                    />
                    {row ? (
                      <Link href={hrefFor(row.id)} className="hover:underline">
                        {entry.organization_name}
                      </Link>
                    ) : (
                      entry.organization_name
                    )}
                  </div>
                </TableCell>
                <TableCell>
                  <div className="flex flex-wrap gap-1.5">
                    {entry.coordinator && (
                      <Badge variant="secondary">Coordinator</Badge>
                    )}
                    {row && (
                      <Badge variant="secondary">
                        {row.status === "ACTIVE"
                          ? "Member"
                          : "Membership request"}
                      </Badge>
                    )}
                  </div>
                </TableCell>
                <TableCell>
                  {row ? (
                    <div className="flex flex-wrap gap-1.5">
                      <StatusBadge>{membershipLabel(row)}</StatusBadge>
                      {row.is_primary && row.status === "ACTIVE" && (
                        <Badge variant="secondary">Primary</Badge>
                      )}
                    </div>
                  ) : (
                    "—"
                  )}
                </TableCell>
                <TableCell>
                  <div className="flex items-center gap-2">
                    {entry.can_manage && (
                      <Button
                        variant="outline"
                        size="sm"
                        nativeButton={false}
                        role="link"
                        render={
                          <Link
                            href={`/dashboard/my-organizations/manage/${encodeURIComponent(entry.organization_id)}`}
                          />
                        }
                      >
                        Manage
                      </Button>
                    )}
                    {actions.length > 0 && (
                      <ActionMenu
                        name={entry.organization_name}
                        actions={actions}
                      />
                    )}
                  </div>
                </TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
      <DataTablePagination {...paging} pageSize={20} />
    </div>
  )
}

export function OwnerMembershipTable({
  rows,
  editable,
  onAction,
  hrefFor,
  onOpen,
  ...paging
}: Paging & {
  rows: OwnMembership[]
  editable: boolean
  hrefFor: (id: string) => string
  onOpen: (id: string) => void
  onAction: (row: OwnMembership, action: "leave" | "make-primary") => void
}) {
  return (
    <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
      <Table
        aria-label="Organization / Institution memberships"
        className="min-w-[900px] table-fixed text-sm"
      >
        <TableHeader>
          <TableRow>
            <TableHead className="w-16 pl-4">No</TableHead>
            <TableHead className="w-[30%]">
              Organization / Institution
            </TableHead>
            <TableHead className="w-44">Status</TableHead>
            <TableHead className="w-36">Requested</TableHead>
            <TableHead>Review feedback</TableHead>
            <TableHead className="w-20">Action</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row, index) => {
            const actions = [
              {
                label: "View details",
                run: () => onOpen(row.id),
                destructive: false,
              },
            ]
            if (editable && row.status === "ACTIVE" && !row.is_primary)
              actions.push({
                label: "Make primary",
                run: () => onAction(row, "make-primary"),
                destructive: false,
              })
            if (
              editable &&
              ["ACTIVE", "PENDING", "REVISION_REQUIRED"].includes(row.status)
            )
              actions.push({
                label:
                  row.status !== "ACTIVE"
                    ? "Withdraw request"
                    : "Leave organization / institution",
                run: () => onAction(row, "leave"),
                destructive: true,
              })
            return (
              <TableRow key={row.id}>
                <TableCell className="pl-4">
                  {(paging.page - 1) * 20 + index + 1}
                </TableCell>
                <TableCell
                  className="truncate font-medium"
                  title={row.organization_name}
                >
                  <Link
                    className="block truncate hover:underline"
                    href={hrefFor(row.id)}
                  >
                    {row.organization_name}
                  </Link>
                </TableCell>
                <TableCell>
                  <div className="flex flex-wrap gap-1.5">
                    <StatusBadge>{membershipLabel(row)}</StatusBadge>
                    {row.is_primary && row.status === "ACTIVE" && (
                      <Badge variant="secondary">Primary</Badge>
                    )}
                  </div>
                </TableCell>
                <TableCell className="text-muted-foreground">
                  {organizationDate(row.created_at)}
                </TableCell>
                <TableCell
                  className="truncate text-muted-foreground"
                  title={row.review_comment ?? undefined}
                >
                  {row.review_comment || "—"}
                </TableCell>
                <TableCell>
                  <ActionMenu name={row.organization_name} actions={actions} />
                </TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
      <DataTablePagination {...paging} pageSize={20} />
    </div>
  )
}

export function OwnerOrganizationRequestsTable({
  rows,
  hrefFor,
  onOpen,
  ...paging
}: Paging & {
  rows: OrganizationRequest[]
  hrefFor: (id: string) => string
  onOpen: (id: string) => void
}) {
  return (
    <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
      <Table
        aria-label="Organization / Institution requests"
        className="min-w-[900px] table-fixed text-sm"
      >
        <TableHeader>
          <TableRow>
            <TableHead className="w-16 pl-4">No</TableHead>
            <TableHead className="w-[30%]">
              Organization / Institution
            </TableHead>
            <TableHead className="w-44">Status</TableHead>
            <TableHead className="w-36">Submitted</TableHead>
            <TableHead>Review feedback</TableHead>
            <TableHead className="w-20">Action</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row, index) => (
            <TableRow key={row.id}>
              <TableCell className="pl-4">
                {(paging.page - 1) * 20 + index + 1}
              </TableCell>
              <TableCell className="font-medium">
                <Link
                  className="block truncate hover:underline"
                  href={hrefFor(row.id)}
                  title={row.organization_name}
                >
                  {row.organization_name}
                </Link>
              </TableCell>
              <TableCell>
                <StatusBadge>
                  {row.status === "REVISION_REQUIRED"
                    ? "Changes requested"
                    : row.status === "PENDING"
                      ? "Awaiting review"
                      : workflowLabel(row.status)}
                </StatusBadge>
              </TableCell>
              <TableCell className="text-muted-foreground">
                {organizationDate(row.submitted_at)}
              </TableCell>
              <TableCell
                className="truncate text-muted-foreground"
                title={row.review_comment ?? undefined}
              >
                {row.review_comment || "—"}
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={row.organization_name}
                  actions={[
                    {
                      label:
                        row.status === "REVISION_REQUIRED"
                          ? "Review and update"
                          : "View request",
                      run: () => onOpen(row.id),
                    },
                  ]}
                />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <DataTablePagination {...paging} pageSize={20} />
    </div>
  )
}
