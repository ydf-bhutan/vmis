"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { Badge } from "@/components/ui/badge"
import Link from "next/link"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DataTableSkeletonFooter,
  DataTableSkeletonRows,
} from "@/components/data-table-skeleton"
import {
  Table,
  TableFrame,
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
  loading?: boolean
}

export function OwnOrganizationsTable({
  rows,
  hrefFor,
  onOpen,
  onAction,
  editable,
  loading,
  ...paging
}: Paging & {
  rows: OwnOrganizationEntry[]
  hrefFor: (id: string) => string
  onOpen: (id: string) => void
  onAction: (row: OwnMembership, action: "leave" | "make-primary") => void
  editable: boolean
}) {
  return (
    <TableFrame aria-busy={loading}>
      <Table
        responsive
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
          {loading && <DataTableSkeletonRows columns={4} rows={3} avatar />}
          {(loading ? [] : rows).map((entry) => {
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
                <TableCell mobile="title" className="font-medium">
                  <div className="flex min-w-0 items-center gap-3">
                    <OrganizationLogo
                      fileId={entry.logo_file_id}
                      path={`/api/v1/organizations/${encodeURIComponent(entry.organization_id)}/logo-url`}
                      className="size-9 shrink-0"
                      decorative
                    />
                    {row ? (
                      <Link
                        href={hrefFor(row.id)}
                        className="hover:text-primary-text"
                      >
                        {entry.organization_name}
                      </Link>
                    ) : (
                      entry.organization_name
                    )}
                  </div>
                </TableCell>
                <TableCell mobileLabel="Relationship">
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
                <TableCell mobile="status">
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
                <TableCell mobile="wide">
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
      {loading ? (
        <DataTableSkeletonFooter />
      ) : (
        <DataTablePagination {...paging} pageSize={20} />
      )}
    </TableFrame>
  )
}

export function OwnerMembershipTable({
  rows,
  editable,
  onAction,
  hrefFor,
  onOpen,
  loading,
  ...paging
}: Paging & {
  rows: OwnMembership[]
  editable: boolean
  hrefFor: (id: string) => string
  onOpen: (id: string) => void
  onAction: (row: OwnMembership, action: "leave" | "make-primary") => void
}) {
  return (
    <TableFrame aria-busy={loading}>
      <Table
        responsive
        aria-label="Organization / Institution memberships"
        className="min-w-[900px] table-fixed text-sm"
      >
        <TableHeader>
          <TableRow>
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
          {loading && <DataTableSkeletonRows columns={5} rows={3} />}
          {(loading ? [] : rows).map((row) => {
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
                <TableCell
                  mobile="title"
                  className="truncate font-medium"
                  title={row.organization_name}
                >
                  <Link
                    className="block truncate hover:text-primary-text"
                    href={hrefFor(row.id)}
                  >
                    {row.organization_name}
                  </Link>
                </TableCell>
                <TableCell mobile="status">
                  <div className="flex flex-wrap gap-1.5">
                    <StatusBadge>{membershipLabel(row)}</StatusBadge>
                    {row.is_primary && row.status === "ACTIVE" && (
                      <Badge variant="secondary">Primary</Badge>
                    )}
                  </div>
                </TableCell>
                <TableCell
                  mobileLabel="Requested"
                  className="text-muted-foreground"
                >
                  {organizationDate(row.created_at)}
                </TableCell>
                <TableCell
                  mobile="wide"
                  mobileLabel="Review feedback"
                  className="truncate text-muted-foreground"
                  title={row.review_comment ?? undefined}
                >
                  {row.review_comment || "—"}
                </TableCell>
                <TableCell mobile="action">
                  <ActionMenu name={row.organization_name} actions={actions} />
                </TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
      {loading ? (
        <DataTableSkeletonFooter />
      ) : (
        <DataTablePagination {...paging} pageSize={20} />
      )}
    </TableFrame>
  )
}

export function OwnerOrganizationRequestsTable({
  rows,
  hrefFor,
  onOpen,
  loading,
  ...paging
}: Paging & {
  rows: OrganizationRequest[]
  hrefFor: (id: string) => string
  onOpen: (id: string) => void
}) {
  return (
    <TableFrame aria-busy={loading}>
      <Table
        responsive
        aria-label="Organization / Institution requests"
        className="min-w-[900px] table-fixed text-sm"
      >
        <TableHeader>
          <TableRow>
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
          {loading && <DataTableSkeletonRows columns={5} rows={3} />}
          {(loading ? [] : rows).map((row) => (
            <TableRow key={row.id}>
              <TableCell mobile="title" className="font-medium">
                <Link
                  className="block truncate hover:text-primary-text"
                  href={hrefFor(row.id)}
                  title={row.organization_name}
                >
                  {row.organization_name}
                </Link>
              </TableCell>
              <TableCell mobile="status">
                <StatusBadge>
                  {row.status === "REVISION_REQUIRED"
                    ? "Changes requested"
                    : row.status === "PENDING"
                      ? "Awaiting review"
                      : workflowLabel(row.status)}
                </StatusBadge>
              </TableCell>
              <TableCell
                mobileLabel="Submitted"
                className="text-muted-foreground"
              >
                {organizationDate(row.submitted_at)}
              </TableCell>
              <TableCell
                mobile="wide"
                mobileLabel="Review feedback"
                className="truncate text-muted-foreground"
                title={row.review_comment ?? undefined}
              >
                {row.review_comment || "—"}
              </TableCell>
              <TableCell mobile="action">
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
      {loading ? (
        <DataTableSkeletonFooter />
      ) : (
        <DataTablePagination {...paging} pageSize={20} />
      )}
    </TableFrame>
  )
}
