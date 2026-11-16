"use client"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { StaffPortfolio } from "@/features/portfolios/components/portfolio-content"
import { ArrowLeft, UsersRound } from "lucide-react"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import { usePathname, useRouter } from "next/navigation"
import Link from "next/link"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Switch } from "@/components/ui/switch"
import { Label } from "@/components/ui/label"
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
  ActionMenu,
  RecordPage,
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
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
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
          headers={["Coordinator", "Email", "Assignments", "Actions"]}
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
                  name={row.username}
                  avatar={
                    <ReviewAvatar
                      name={row.username}
                      fileId={row.avatar_file_id}
                      path={`/api/v1/admin/coordinators/${encodeURIComponent(row.id)}/avatar-url`}
                    />
                  }
                />
              </TableCell>
              <TableCell>{row.email}</TableCell>
              <TableCell>
                <Button variant="ghost" onClick={() => setSelected(row.id)}>
                  View assignments
                </Button>
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={row.username}
                  actions={[
                    { label: "View Details", run: () => setSelected(row.id) },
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
  flat = false,
}: {
  assignment: Assignment
  showTarget?: boolean
  flat?: boolean
}) {
  const access = usePermissions(),
    mutation = useEndAssignment(),
    [confirm, setConfirm] = useState(false)
  const area = Boolean(assignment.administrative_area_id)
  return (
    <div className={flat ? "space-y-3" : "space-y-3 rounded-lg border p-4"}>
      <DetailFields
        surface={flat ? "plain" : undefined}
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
          ["Status", assignment.is_active ? "Active" : "Ended"],
          ["Started", formatDate(assignment.started_at)],
          ["Ended", formatDate(assignment.ended_at)],
          ["Primary", assignment.is_primary ? "Yes" : "No"],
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
            <section className="space-y-4" aria-label="Coordinator assignments">
              <h2 className="text-base font-semibold">
                Coordinator assignments
              </h2>
              {[
                ...row.organization_assignments,
                ...row.administrative_area_assignments,
              ].map((assignment) => (
                <Card key={assignment.id}>
                  <CardContent>
                    <AssignmentRecord assignment={assignment} flat />
                  </CardContent>
                </Card>
              ))}
              {!row.organization_assignments.length &&
                !row.administrative_area_assignments.length && (
                  <p className="text-sm text-muted-foreground">
                    No assignments were returned.
                  </p>
                )}
            </section>
          </div>
        )}
      </QueryState>
    </section>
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
    <section className="space-y-3">
      <h2 className="text-sm font-medium">Coordinator assignments</h2>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
        emptyMessage="No coordinator assignments found."
      >
        <div className="space-y-3">
          {query.data?.data.map((assignment) => (
            <div key={assignment.id} className="space-y-2">
              <RelatedPerson id={assignment.user_id} />
              <AssignmentRecord assignment={assignment} showTarget={false} />
            </div>
          ))}
          <DataTablePagination
            page={page}
            pageSize={10}
            totalItems={query.data?.meta.total_items ?? 0}
            onPageChange={setPage}
          />
        </div>
      </QueryState>
    </section>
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
    [primary, setPrimary] = useState(true),
    [confirm, setConfirm] = useState(false)
  const target = type === "ORGANIZATION" ? organization : area
  return (
    <RecordPage
      title="Add Coordinator"
      description="Choose an existing user and the organization / institution or Dzongkhag they will coordinate."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <div className="space-y-4">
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
        />
        {type === "ORGANIZATION" ? (
          <OrganizationChoice
            value={organization}
            onChange={setOrganization}
            disabled={mutation.isPending}
          />
        ) : (
          <LocationFilter
            dzongkhag
            value={area}
            onChange={setArea}
            disabled={mutation.isPending}
          />
        )}
        <div className="flex items-center gap-2">
          <Switch
            id="primary-assignment"
            checked={primary}
            onCheckedChange={setPrimary}
            disabled={mutation.isPending}
          />
          <Label htmlFor="primary-assignment">Primary assignment</Label>
        </div>
        <Button
          disabled={!user || !target || mutation.isPending}
          onClick={() => setConfirm(true)}
        >
          Review Assignment
        </Button>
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
                primary,
              })
              onClose()
            }}
            onCancel={() => setConfirm(false)}
          />
        )}
      </div>
    </RecordPage>
  )
}
