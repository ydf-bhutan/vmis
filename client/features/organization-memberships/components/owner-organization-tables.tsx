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
} from "../api/owner-api"

type Paging = {
  page: number
  totalItems: number
  onPageChange: (page: number) => void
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
