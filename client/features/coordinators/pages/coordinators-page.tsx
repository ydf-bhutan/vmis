"use client"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { StaffPortfolio } from "@/features/portfolios/components/portfolio-content"
import { ArrowLeft, ClipboardList, History, UsersRound } from "lucide-react"
import { ProfileSection } from "@/components/profile-section"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import { usePathname, useRouter } from "next/navigation"
import Link from "next/link"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { StatusBadge } from "@/components/ui/status-badge"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import type { LocationSummary } from "@/features/locations/types"
import type { Assignment } from "../types/coordinator"
import {
  useCoordinators,
  useCoordinator,
  useOrganizationAssignments,
  useEndAssignment,
  useReplaceAssignment,
  useAssignCoordinator,
} from "../hooks/use-coordinators"
import {
  ManagementPage,
  FilterBar,
  ManagementPagination as DataTablePagination,
  SearchField,
  Choice,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  WorkflowStatus,
  ActionMenu,
  DetailFields,
  RelatedPerson,
  Person,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import {
  LocationFilter,
  LocationName,
  OrganizationChoice,
  OrganizationName,
  UserChoice,
} from "@/features/management/components/management-selectors"
import { formatDate, workflowLabel } from "@/features/management/lib/workflow"
export function CoordinatorsPage() {
  return (
    <PermissionGate permissions="coordinators.assignments.read">
      <CoordinatorList />
    </PermissionGate>
  )
}
function CoordinatorList() {
  const access = usePermissions(),
    [search, setSearch] = useState(""),
    [type, setType] = useState(""),
    [active, setActive] = useState(true),
    [organization, setOrganization] = useState<{
      id: string
      name: string
    } | null>(null),
    [area, setArea] = useState<LocationSummary | null>(null),
    [page, setPage] = useState(1),
    [selected, setSelected] = useRecordRoute("/dashboard/coordinators")
  const assigning = usePathname().endsWith("/new"),
    router = useRouter()
  function setAssigning(open: boolean) {
    router.push(
      open ? "/dashboard/coordinators/new" : "/dashboard/coordinators"
    )
  }
  const term = useDebouncedValue(search.trim()),
    query = useCoordinators({
      search: term,
      assignment_type: type,
      active,
      organization_id: organization?.id,
      administrative_area_id: area?.id,
      page,
      page_size: 20,
    })
  function clear() {
    setSearch("")
    setType("")
    setActive(true)
    setOrganization(null)
    setArea(null)
    setPage(1)
  }
  if (selected)
    return (
      <main className="mx-auto w-full max-w-[1150px] min-w-0 p-5 sm:p-7 lg:p-8">
        <CoordinatorDetails id={selected} onClose={() => setSelected("")} />
      </main>
    )
  if (assigning)
    return (
      <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
        <PermissionGate
          permissions={["coordinators.assignments.manage", "users.read"]}
        >
          <ManualAssignment onClose={() => setAssigning(false)} />
        </PermissionGate>
      </main>
    )
  const hasFilters = Boolean(
    [search.trim(), type, !active, organization?.id, area?.id].filter(Boolean)
      .length || page > 1
  )
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
  return (
    <ManagementPage
      title="Coordinators"
      description="Find coordinators, review their assignments, and manage appointments."
    >
      <FilterBar
        action={
          !showEmptyCreate &&
          access.can(["coordinators.assignments.manage", "users.read"]) && (
            <Button onClick={() => setAssigning(true)}>Add Coordinator</Button>
          )
        }
        activeCount={
          [search.trim(), type, !active, organization?.id, area?.id].filter(
            Boolean
          ).length
        }
        onClear={clear}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        advanced={
          type === "ADMINISTRATIVE_AREA" ||
          (type === "ORGANIZATION" && access.can("organizations.read")) ? (
            <>
              {type === "ORGANIZATION" && access.can("organizations.read") && (
                <OrganizationChoice
                  value={organization}
                  onChange={(next) => {
                    setOrganization(next)
                    setPage(1)
                  }}
                />
              )}
              {type === "ADMINISTRATIVE_AREA" && (
                <LocationFilter
                  dzongkhag
                  value={area}
                  onChange={(next) => {
                    setArea(next)
                    setPage(1)
                  }}
                />
              )}
            </>
          ) : undefined
        }
      >
        <SearchField
          label="Search coordinators"
          value={search}
          onChange={(next) => {
            setSearch(next)
            setPage(1)
          }}
        />
        <Choice
          label="Coordinator type"
          value={type || "all"}
          onChange={(next) => {
            setType(next === "all" ? "" : next)
            setOrganization(null)
            setArea(null)
            setPage(1)
          }}
          options={[
            { value: "all", label: "All types" },
            ...["ORGANIZATION", "ADMINISTRATIVE_AREA"].map((value) => ({
              value,
              label: workflowLabel(value),
            })),
          ]}
        />
        <Choice
          label="Assignment status"
          value={active ? "active" : "ended"}
          onChange={(next) => {
            setActive(next === "active")
            setPage(1)
          }}
          options={[
            { value: "active", label: "Active assignments" },
            { value: "ended", label: "Ended assignments" },
          ]}
        />
      </FilterBar>
      <QueryState
        emptyIcon={UsersRound}
        emptyTitle={hasFilters ? "No matching records" : "No coordinators yet"}
        emptyMessage={
          hasFilters
            ? "No coordinators match the selected filters."
            : "Assigned coordinators will appear here."
        }
        emptyAction={
          hasFilters ? (
            <Button variant="outline" onClick={clear}>
              Clear Filters
            </Button>
          ) : (
            access.can(["coordinators.assignments.manage", "users.read"]) && (
              <Button onClick={() => setAssigning(true)}>
                Add Coordinator
              </Button>
            )
          )
        }
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
      >
        <RecordsTable
          headers={["Coordinator", "Username", "Account status", "Actions"]}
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
            <TableRow key={row.id}>
              <TableCell>
                <Person
                  name={row.full_name || row.username}
                  avatar={
                    <ReviewAvatar
                      name={row.full_name || row.username}
                      fileId={row.avatar_file_id}
                      path={`/api/v1/admin/coordinators/${encodeURIComponent(row.id)}/avatar-url`}
                    />
                  }
                />
              </TableCell>
              <TableCell>{row.username}</TableCell>
              <TableCell>
                {row.account_status ? (
                  <WorkflowStatus status={row.account_status} />
                ) : (
                  "?"
                )}
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={row.full_name || row.username}
                  actions={[
                    { label: "View Profile", run: () => setSelected(row.id) },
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
function AssignmentRecord({
  assignment,
  showTarget = true,
  showPerson = false,
}: {
  assignment: Assignment
  showTarget?: boolean
  showPerson?: boolean
}) {
  const access = usePermissions(),
    mutation = useEndAssignment(),
    replacement = useReplaceAssignment(),
    [replacementUser, setReplacementUser] = useState<{
      id: string
      name: string
    } | null>(null),
    [replacing, setReplacing] = useState(false),
    [confirm, setConfirm] = useState(false)
  const area = Boolean(assignment.administrative_area_id)
  return (
    <div className={showPerson ? "space-y-5" : "space-y-3"}>
      {showPerson && (
        <div className="flex flex-wrap items-center justify-between gap-3 pb-2">
          <RelatedPerson id={assignment.user_id} />
          <StatusBadge>{assignment.is_active ? "Active" : "Ended"}</StatusBadge>
        </div>
      )}
      <DetailFields
        surface="plain"
        fields={[
          [
            "Role",
            workflowLabel(area ? "ADMINISTRATIVE_AREA" : "ORGANIZATION"),
          ],
          ...(showTarget
            ? [
                [
                  "Assignment",
                  area ? (
                    <LocationName
                      key="area"
                      id={assignment.administrative_area_id}
                    />
                  ) : (
                    <OrganizationName
                      key="organization"
                      id={assignment.organization_id}
                    />
                  ),
                ] as [string, React.ReactNode],
              ]
            : []),
          ...(!showPerson
            ? [
                ["Status", assignment.is_active ? "Active" : "Ended"] as [
                  string,
                  React.ReactNode,
                ],
              ]
            : []),
          ["Started", formatDate(assignment.started_at)],
          ["Ended", formatDate(assignment.ended_at)],
          ["Source", workflowLabel(assignment.source)],
          [
            "Assigned by",
            assignment.assigned_by_user_id ? (
              <RelatedPerson
                key="assigner"
                id={assignment.assigned_by_user_id}
              />
            ) : (
              "—"
            ),
          ],
        ]}
      />
      <div className="flex flex-wrap gap-2">
        {assignment.is_active &&
          access.can("coordinators.assignments.manage") && (
            <Button
              variant="outline"
              disabled={mutation.isPending}
              onClick={() => setConfirm(true)}
            >
              End Assignment
            </Button>
          )}
        {assignment.is_active &&
          access.can(["coordinators.assignments.manage", "users.read"]) && (
            <Button variant="outline" onClick={() => setReplacing(true)}>
              Replace Coordinator
            </Button>
          )}
        {assignment.source_application_id &&
          access.can("coordinators.applications.read_all") && (
            <Button
              variant="outline"
              nativeButton={false}
              render={
                <Link
                  href={`/dashboard/coordinator-applications/${encodeURIComponent(assignment.source_application_id)}`}
                />
              }
            >
              View Source Application
            </Button>
          )}
      </div>
      {replacing && (
        <ReviewConfirmation
          withComment={false}
          title="Replace Coordinator"
          description="Choose the new coordinator. The current assignment ends only when the replacement succeeds; its history will be retained."
          confirmLabel="Replace Coordinator"
          pending={replacement.isPending}
          onConfirm={async () => {
            if (!replacementUser)
              throw new Error("Select a replacement coordinator.")
            await replacement.mutateAsync({
              id: assignment.id,
              area,
              userId: replacementUser.id,
            })
          }}
          onCancel={() => {
            setReplacing(false)
            setReplacementUser(null)
          }}
          wide
        >
          <UserChoice
            label="New coordinator"
            value={replacementUser}
            onChange={setReplacementUser}
            disabled={replacement.isPending}
          />
        </ReviewConfirmation>
      )}
      {confirm && (
        <ReviewConfirmation
          withComment={false}
          title="End Coordinator Assignment"
          description="This removes the active assignment and preserves historical records. The coordinator loses access supplied by this assignment."
          confirmLabel="End Assignment"
          destructive
          pending={mutation.isPending}
          onConfirm={() => mutation.mutateAsync({ id: assignment.id, area })}
          onCancel={() => setConfirm(false)}
        />
      )}
    </div>
  )
}
function CoordinatorDetails({
  id,
  onClose,
}: {
  id: string
  onClose: () => void
}) {
  const query = useCoordinator(id),
    row = query.data
  const assignments = row
    ? [...row.organization_assignments, ...row.administrative_area_assignments]
    : []
  const activeAssignments = assignments.filter(
    (assignment) => assignment.is_active
  )
  const pastAssignments = assignments
    .filter((assignment) => !assignment.is_active)
    .sort((a, b) =>
      (b.ended_at ?? b.started_at).localeCompare(a.ended_at ?? a.started_at)
    )
  return (
    <section className="space-y-6" aria-label="Coordinator portfolio">
      <Button variant="outline" onClick={onClose}>
        <ArrowLeft /> Back
      </Button>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {row && (
          <div className="space-y-6">
            <StaffPortfolio
              kind="coordinators"
              userId={id}
              avatarPath={`/api/v1/admin/coordinators/${encodeURIComponent(row.user.id)}/avatar-url`}
              fallback={{
                name: row.user.username,
                email: row.user.email,
                fileId: row.user.avatar_file_id,
                roles: row.roles,
              }}
            />
            <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
              <section className="min-w-0" aria-label="Coordinator assignments">
                <ProfileSection
                  title="Coordinator assignments"
                  icon={ClipboardList}
                >
                  {activeAssignments.length ? (
                    <div className="divide-y divide-border">
                      {activeAssignments.map((assignment) => (
                        <div
                          key={assignment.id}
                          className="py-5 first:pt-0 last:pb-0"
                        >
                          <AssignmentRecord assignment={assignment} />
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground">
                      No active assignments.
                    </p>
                  )}
                </ProfileSection>
              </section>
              <AssignmentHistory assignments={pastAssignments} />
            </div>
          </div>
        )}
      </QueryState>
    </section>
  )
}
function AssignmentHistory({ assignments }: { assignments: Assignment[] }) {
  const access = usePermissions()
  return (
    <ProfileSection title="Assignment history" icon={History}>
      {assignments.length ? (
        <ol className="divide-y divide-border">
          {assignments.map((assignment) => (
            <li
              key={assignment.id}
              className="min-w-0 space-y-3 py-4 first:pt-0 last:pb-0"
            >
              <div className="space-y-1">
                <p className="text-sm font-medium [overflow-wrap:anywhere]">
                  {assignment.administrative_area_id ? (
                    <LocationName id={assignment.administrative_area_id} />
                  ) : (
                    <OrganizationName id={assignment.organization_id} />
                  )}
                </p>
                <p className="text-sm text-muted-foreground">
                  {workflowLabel(
                    assignment.administrative_area_id
                      ? "ADMINISTRATIVE_AREA"
                      : "ORGANIZATION"
                  )}
                </p>
              </div>
              <dl className="space-y-2 text-sm">
                <div>
                  <dt className="text-muted-foreground">Started</dt>
                  <dd>{formatDate(assignment.started_at)}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Ended</dt>
                  <dd>{formatDate(assignment.ended_at)}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Source</dt>
                  <dd>{workflowLabel(assignment.source)}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Assigned by</dt>
                  <dd className="mt-1">
                    {assignment.assigned_by_user_id ? (
                      <RelatedPerson id={assignment.assigned_by_user_id} />
                    ) : (
                      "—"
                    )}
                  </dd>
                </div>
              </dl>
              {assignment.source_application_id &&
                access.can("coordinators.applications.read_all") && (
                  <Button
                    variant="outline"
                    size="sm"
                    nativeButton={false}
                    render={
                      <Link
                        href={`/dashboard/coordinator-applications/${encodeURIComponent(assignment.source_application_id)}`}
                      />
                    }
                  >
                    View Source Application
                  </Button>
                )}
            </li>
          ))}
        </ol>
      ) : (
        <p className="text-sm text-muted-foreground">No past assignments.</p>
      )}
    </ProfileSection>
  )
}
export function OrganizationAssignments({
  organizationId,
}: {
  organizationId: string
}) {
  const [page, setPage] = useState(1),
    query = useOrganizationAssignments(organizationId, page)
  return (
    <Card>
      <CardContent className="space-y-5">
        <h2 className="text-base font-semibold">Coordinator assignments</h2>
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
          empty={!query.data?.data.length && page === 1}
          emptyMessage="No coordinator assignments found."
        >
          <div>
            <div className="divide-y divide-border">
              {query.data?.data.map((assignment) => (
                <div key={assignment.id} className="py-5 first:pt-0 last:pb-5">
                  <AssignmentRecord
                    assignment={assignment}
                    showTarget={false}
                    showPerson
                  />
                </div>
              ))}
            </div>
            {((query.data?.meta.total_items ?? 0) > 10 || page > 1) && (
              <DataTablePagination
                page={page}
                pageSize={10}
                totalItems={query.data?.meta.total_items ?? 0}
                onPageChange={setPage}
              />
            )}
          </div>
        </QueryState>
      </CardContent>
    </Card>
  )
}
function ManualAssignment({ onClose }: { onClose: () => void }) {
  const access = usePermissions(),
    mutation = useAssignCoordinator(),
    [type, setType] = useState(
      access.can("organizations.read") ? "ORGANIZATION" : "ADMINISTRATIVE_AREA"
    ),
    [user, setUser] = useState<{ id: string; name: string } | null>(null),
    [organization, setOrganization] = useState<{
      id: string
      name: string
    } | null>(null),
    [area, setArea] = useState<LocationSummary | null>(null),
    [confirm, setConfirm] = useState(false)
  const target = type === "ORGANIZATION" ? organization : area
  return (
    <CatalogEditorSection
      title="Add Coordinator"
      description="Choose a person and where they will coordinate."
      icon={ClipboardList}
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form
        className="space-y-8"
        onSubmit={(event) => {
          event.preventDefault()
          if (user && target && !mutation.isPending) setConfirm(true)
        }}
      >
        <section
          aria-labelledby="coordinator-details-heading"
          className="space-y-5"
        >
          <div className="space-y-1">
            <h2
              id="coordinator-details-heading"
              className="text-base font-semibold"
            >
              Coordinator details
            </h2>
            <p className="text-sm text-muted-foreground">
              Select the coordinator type and an existing user.
            </p>
          </div>
          <Choice
            label="Coordinator type"
            value={type}
            onChange={(next) => {
              setType(next)
              setOrganization(null)
              setArea(null)
            }}
            options={[
              ...(access.can("organizations.read")
                ? [{ value: "ORGANIZATION", label: "Cluster Coordinator" }]
                : []),
              { value: "ADMINISTRATIVE_AREA", label: "Dzongkhag Coordinator" },
            ]}
            disabled={mutation.isPending}
          />
          <UserChoice
            value={user}
            onChange={setUser}
            disabled={mutation.isPending}
            searchInDropdown
          />
        </section>
        <section
          aria-labelledby="coordinator-assignment-heading"
          className="space-y-5 border-t pt-7"
        >
          <div className="space-y-1">
            <h2
              id="coordinator-assignment-heading"
              className="text-base font-semibold"
            >
              Assignment
            </h2>
            <p className="text-sm text-muted-foreground">
              {type === "ORGANIZATION"
                ? "Select the Organization / Institution they will coordinate."
                : "Select the Dzongkhag they will coordinate."}
            </p>
          </div>
          {type === "ORGANIZATION" ? (
            <OrganizationChoice
              value={organization}
              onChange={setOrganization}
              disabled={mutation.isPending}
              searchInDropdown
            />
          ) : (
            <LocationFilter
              dzongkhag
              value={area}
              onChange={setArea}
              disabled={mutation.isPending}
            />
          )}
        </section>
        <div className="flex flex-wrap justify-end gap-2 border-t pt-5">
          <Button
            type="button"
            variant="outline"
            disabled={mutation.isPending}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            disabled={!user || !target || mutation.isPending}
          >
            Review Assignment
          </Button>
        </div>
        {confirm && user && target && (
          <ReviewConfirmation
            withComment={false}
            title="Assign Coordinator"
            description={`Assign ${user.name} as ${workflowLabel(type)} for ${target.name}? This grants coordinator access for the selected appointment.`}
            confirmLabel="Assign Coordinator"
            pending={mutation.isPending}
            onConfirm={async () => {
              await mutation.mutateAsync({
                userId: user.id,
                targetId: target.id,
                area: type === "ADMINISTRATIVE_AREA",
              })
              onClose()
            }}
            onCancel={() => setConfirm(false)}
          />
        )}
      </form>
    </CatalogEditorSection>
  )
}
