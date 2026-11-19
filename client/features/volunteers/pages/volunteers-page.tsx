"use client"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { PortfolioContent } from "@/features/portfolios/components/portfolio-content"
import { usePortfolio } from "@/features/portfolios/hooks"
import { ArrowLeft, HeartHandshake } from "lucide-react"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { useVolunteers } from "../hooks/use-volunteers"
import {
  ManagementPage,
  FilterBar,
  ManagementPagination as DataTablePagination,
  SearchField,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  WorkflowStatus,
  ActionMenu,
  Person,
} from "@/features/management/components/workflow-ui"
import type { ConsentMode } from "@/features/management/lib/workflow"
export function VolunteersPage({
  organizationId,
  organizationName,
}: { organizationId?: string; organizationName?: string } = {}) {
  return (
    <PermissionGate
      permissions={["volunteers.read_all", "volunteers.read_scoped"]}
      mode="any"
    >
      <VolunteerList
        organizationId={organizationId}
        organizationName={organizationName}
      />
    </PermissionGate>
  )
}
function VolunteerList({
  organizationId,
  organizationName,
}: {
  organizationId?: string
  organizationName?: string
}) {
  const access = usePermissions(),
    mode: ConsentMode = access.can("volunteers.read_all")
      ? "admin"
      : "coordinator",
    [search, setSearch] = useState(""),
    [page, setPage] = useState(1),
    [selected] = useRecordRoute("/dashboard/volunteers")
  const router = useRouter()
  const currentUser = useCurrentUser()
  const params = new URLSearchParams()
  if (organizationId) params.set("organization_id", organizationId)
  if (organizationId && organizationName)
    params.set("organization_name", organizationName)
  const suffix = params.size ? `?${params}` : ""
  function setSelected(id: string) {
    router.push(
      `/dashboard/volunteers${id ? `/${encodeURIComponent(id)}` : ""}${suffix}`
    )
  }
  const term = useDebouncedValue(search.trim()),
    query = useVolunteers(mode, {
      search: term,
      page,
      page_size: 20,
      organization_id: organizationId,
    })
  if (selected)
    return (
      <main className="mx-auto w-full max-w-[1150px] min-w-0 p-5 sm:p-7 lg:p-8">
        <VolunteerDetails
          mode={mode}
          id={selected}
          onClose={() => setSelected("")}
        />
      </main>
    )
  const hasFilters = Boolean([search.trim()].filter(Boolean).length || page > 1)
  return (
    <ManagementPage
      title="Volunteers"
      description={
        organizationId
          ? `Active volunteer members of ${organizationName || "this Organization / Institution"}.`
          : "Browse volunteer profiles and review their readiness to participate."
      }
    >
      <FilterBar
        activeCount={[search.trim()].filter(Boolean).length}
        onClear={() => {
          setSearch("")
          setPage(1)
        }}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        action={
          organizationId &&
          access.can("organizations.memberships.read_scoped") ? (
            <Button
              variant="outline"
              nativeButton={false}
              role="link"
              render={
                <Link href={`/dashboard/organization-memberships?${params}`} />
              }
            >
              Manage memberships and requests
            </Button>
          ) : undefined
        }
      >
        <SearchField
          label="Search Volunteers"
          value={search}
          onChange={(next) => {
            setSearch(next)
            setPage(1)
          }}
        />
      </FilterBar>
      <QueryState
        emptyIcon={HeartHandshake}
        emptyTitle={hasFilters ? "No matching records" : "No volunteers yet"}
        emptyMessage={
          hasFilters
            ? "No Volunteers match your search."
            : "Volunteer profiles will appear here when they are available."
        }
        emptyAction={
          hasFilters ? (
            <Button
              variant="outline"
              onClick={() => {
                setSearch("")
                setPage(1)
              }}
            >
              Clear filters
            </Button>
          ) : null
        }
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
      >
        <RecordsTable
          headers={["Volunteer", "Username", "Account status", "Actions"]}
          footer={
            <DataTablePagination
              page={page}
              pageSize={20}
              totalItems={query.data?.meta.total_items ?? 0}
              onPageChange={setPage}
            />
          }
        >
          {query.data?.data.map((row) => (
            <TableRow key={row.user_id}>
              <TableCell>
                <div className="flex min-w-0 flex-wrap items-center gap-2">
                  <Person
                    avatar={
                      <ReviewAvatar
                        name={
                          [row.first_name, row.middle_name, row.last_name]
                            .filter(Boolean)
                            .join(" ") ||
                          row.full_name ||
                          row.username
                        }
                        fileId={row.avatar_file_id}
                        path={`/api/v1/${mode}/volunteers/${encodeURIComponent(row.user_id)}/avatar-url`}
                      />
                    }
                    name={
                      [row.first_name, row.middle_name, row.last_name]
                        .filter(Boolean)
                        .join(" ") ||
                      row.full_name ||
                      row.username
                    }
                  />
                  {currentUser.data?.id === row.user_id && (
                    <Badge variant="secondary">You</Badge>
                  )}
                </div>
              </TableCell>
              <TableCell>{row.username}</TableCell>
              <TableCell>
                <WorkflowStatus status={row.account_status} />
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={row.username}
                  actions={[
                    {
                      label: "View Profile",
                      run: () => setSelected(row.user_id),
                    },
                  ]}
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </ManagementPage>
  )
}
function VolunteerDetails({
  mode,
  id,
  onClose,
}: {
  mode: ConsentMode
  id: string
  onClose: () => void
}) {
  const access = usePermissions(),
    query = usePortfolio({ kind: "volunteers", userId: id }),
    row = query.data
  return (
    <section className="space-y-6" aria-label="Volunteer portfolio">
      <Button variant="outline" onClick={onClose}>
        <ArrowLeft /> Back
      </Button>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {row && (
          <PortfolioContent
            data={row}
            avatarPath={`/api/v1/${mode}/volunteers/${encodeURIComponent(id)}/avatar-url`}
            showBlockingReasons
            participationAction={
              access.can(
                [
                  "volunteers.consents.read_all",
                  "volunteers.consents.read_scoped",
                ],
                "any"
              ) ? (
                <Button
                  variant="outline"
                  nativeButton={false}
                  role="link"
                  render={
                    <Link
                      href={`/dashboard/volunteer-consents?volunteer_search=${encodeURIComponent(row.account.username)}`}
                    />
                  }
                >
                  View Consent
                </Button>
              ) : undefined
            }
          />
        )}
      </QueryState>
    </section>
  )
}
