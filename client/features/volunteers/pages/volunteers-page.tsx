"use client"
import { HeartHandshake } from "lucide-react"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import Link from "next/link"
import { Button } from "@/components/ui/button"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { useVolunteers, useVolunteer } from "../hooks/use-volunteers"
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
  RecordPage,
  DetailFields,
  Person,
} from "@/features/management/components/workflow-ui"
import { LocationName } from "@/features/management/components/management-selectors"
import {
  workflowLabel,
  type ConsentMode,
} from "@/features/management/lib/workflow"
export function VolunteersPage() {
  return (
    <PermissionGate
      permissions={["volunteers.read_all", "volunteers.read_scoped"]}
      mode="any"
    >
      <VolunteerList />
    </PermissionGate>
  )
}
function VolunteerList() {
  const access = usePermissions(),
    mode: ConsentMode = access.can("volunteers.read_all")
      ? "admin"
      : "coordinator",
    [search, setSearch] = useState(""),
    [page, setPage] = useState(1),
    [selected, setSelected] = useRecordRoute("/dashboard/volunteers")
  const term = useDebouncedValue(search.trim()),
    query = useVolunteers(mode, { search: term, page, page_size: 20 })
  if (selected)
    return (
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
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
      description="Browse volunteer profiles and review their readiness to participate."
    >
      <FilterBar
        activeCount={[search.trim()].filter(Boolean).length}
        onClear={() => {
          setSearch("")
          setPage(1)
        }}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        total={query.data?.meta.total_items}
        noun="volunteers"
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
                <Person
                  name={
                    [row.first_name, row.middle_name, row.last_name]
                      .filter(Boolean)
                      .join(" ") || row.username
                  }
                />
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
    query = useVolunteer(mode, id),
    row = query.data
  return (
    <RecordPage
      title="Volunteer Profile"
      description="Volunteer information and current participation eligibility."
      onClose={onClose}
    >
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {row && (
          <div className="space-y-5">
            <Person
              name={
                [row.first_name, row.middle_name, row.last_name]
                  .filter(Boolean)
                  .join(" ") || row.username
              }
            />
            <DetailFields
              fields={[
                [
                  "Account status",
                  <WorkflowStatus key="status" status={row.account_status} />,
                ],
                ["Phone", row.profile?.phone],
                [
                  "Location",
                  <LocationName
                    key="location"
                    id={row.profile?.location_id ?? null}
                  />,
                ],
                ["Address", row.profile?.address_text],
                ["Qualification", row.profile?.qualification],
                ["Volunteer term", row.volunteering?.volunteer_term],
                ["Skills", row.volunteering?.skills.join(", ")],
                ["Interests", row.volunteering?.interests.join(", ")],
                [
                  "Membership status",
                  row.eligibility.organization_membership_status
                    ? workflowLabel(
                        row.eligibility.organization_membership_status
                      )
                    : "—",
                ],
                [
                  "Consent status",
                  row.eligibility.consent_status
                    ? workflowLabel(row.eligibility.consent_status)
                    : "—",
                ],
                [
                  "Eligible for participation",
                  row.eligibility.eligible_for_participation ? "Yes" : "No",
                ],
              ]}
            />
            {row.eligibility.blocking_reasons.length > 0 && (
              <div>
                <h2 className="text-sm font-medium">
                  Participation requirements
                </h2>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                  {row.eligibility.blocking_reasons.map((reason) => (
                    <li key={reason}>{workflowLabel(reason)}</li>
                  ))}
                </ul>
              </div>
            )}
            {access.can(
              [
                "volunteers.consents.read_all",
                "volunteers.consents.read_scoped",
              ],
              "any"
            ) && (
              <Button
                variant="outline"
                nativeButton={false}
                render={
                  <Link
                    href={`/dashboard/volunteer-consents?volunteer_search=${encodeURIComponent(row.username)}`}
                  />
                }
              >
                View Consent
              </Button>
            )}
          </div>
        )}
      </QueryState>
    </RecordPage>
  )
}
