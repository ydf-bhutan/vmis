"use client"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { StaffPortfolio } from "@/features/portfolios/components/portfolio-content"
import {
  ArrowLeft,
  CirclePause,
  ClipboardList,
  MapPinned,
  School,
  UsersRound,
} from "lucide-react"
import { StatCards } from "@/components/stat-cards"
import { useStatusCounts } from "@/features/management/components/status-cards"
import { ProfileSection } from "@/components/profile-section"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import { usePathname, useRouter } from "next/navigation"
import Link from "next/link"
import { Button } from "@/components/ui/button"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import { Card, CardContent } from "@/components/ui/card"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { StatusBadge } from "@/components/ui/status-badge"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { publicCoordinatorDirectoryRoute } from "@/features/public-coordinators/lib/routes"
import { PublicCoordinatorDirectory } from "@/features/public-coordinators/pages/directory-page"
import { VolunteerShortlists } from "@/features/volunteer-shortlisting/pages/shortlisting-page"
import { coordinatorShortlistListRoute } from "@/features/volunteer-shortlisting/lib/routes"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import type { LocationSummary } from "@/features/locations/types"
import type { Assignment, Coordinator } from "../types/coordinator"
import { ScopedClusterCoordinatorsPage } from "./scoped-cluster-coordinators-page"
import {
  coordinatorKeys,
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
import {
  accountStatusFilterOptions,
  formatDate,
  formatDay,
  formatHours,
  workflowLabel,
} from "@/features/management/lib/workflow"
import { AccountStatusNotice } from "@/features/management/components/account-status-notice"

const typeOptions = [
  { value: "all", label: "All types" },
  { value: "ORGANIZATION", label: "Cluster Coordinators" },
  { value: "ADMINISTRATIVE_AREA", label: "Dzongkhag Coordinators" },
]
// Suspended and deactivated accounts cannot sign in, and keep their assignment.
const accountOptions = accountStatusFilterOptions.flatMap((option) =>
  option.value === "SUSPENDED"
    ? [{ value: "INACTIVE", label: "Inactive accounts" }, option]
    : [option]
)
const cards = [
  { filter: "account", value: "INACTIVE", icon: CirclePause },
  { filter: "type", value: "ORGANIZATION", icon: School },
  { filter: "type", value: "ADMINISTRATIVE_AREA", icon: MapPinned },
] as const

export function CoordinatorsPage({
  showPublicDirectory = false,
  showShortlists = false,
} = {}) {
  const access = usePermissions()
  return (
    <PermissionGate
      permissions={[
        "coordinators.assignments.read",
        "coordinators.assignments.read_scoped",
      ]}
      mode="any"
    >
      {access.can("coordinators.assignments.read") ? (
        <CoordinatorsWorkspace
          showPublicDirectory={showPublicDirectory}
          showShortlists={showShortlists}
        />
      ) : (
        <ScopedClusterCoordinatorsPage />
      )}
    </PermissionGate>
  )
}
function CoordinatorsWorkspace({
  showPublicDirectory,
  showShortlists,
}: {
  showPublicDirectory: boolean
  showShortlists: boolean
}) {
  const [selected, setSelected] = useRecordRoute("/dashboard/coordinators")
  const assigning = usePathname().endsWith("/new")
  const router = useRouter()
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
          <ManualAssignment
            onClose={() => router.push("/dashboard/coordinators")}
          />
        </PermissionGate>
      </main>
    )
  return (
    <ManagementPage
      title="Coordinators"
      description="Manage coordinator assignments and the profiles that appear on the website."
    >
      <Tabs
        value={
          showShortlists
            ? "shortlists"
            : showPublicDirectory
              ? "public-directory"
              : "assignments"
        }
        onValueChange={(tab) =>
          router.push(
            tab === "public-directory"
              ? publicCoordinatorDirectoryRoute
              : tab === "shortlists"
                ? coordinatorShortlistListRoute
                : "/dashboard/coordinators",
            { scroll: false }
          )
        }
      >
        <TabsList aria-label="Coordinators">
          <TabsTrigger value="assignments">Assignments</TabsTrigger>
          <TabsTrigger value="shortlists">Shortlists</TabsTrigger>
          <TabsTrigger value="public-directory">Public directory</TabsTrigger>
        </TabsList>
        <TabsContent value="assignments" className="mt-4 min-w-0">
          <CoordinatorList
            onAdd={() => router.push("/dashboard/coordinators/new")}
            onView={setSelected}
          />
        </TabsContent>
        <TabsContent value="public-directory" className="mt-4 min-w-0">
          <PublicCoordinatorDirectory />
        </TabsContent>
        <TabsContent value="shortlists" className="mt-4 min-w-0">
          <VolunteerShortlists kind="coordinator" />
        </TabsContent>
      </Tabs>
    </ManagementPage>
  )
}

function CoordinatorList({
  onAdd,
  onView,
}: {
  onAdd: () => void
  onView: (id: string) => void
}) {
  const access = usePermissions(),
    [search, setSearch] = useState(""),
    [type, setType] = useState(""),
    [accountStatus, setAccountStatus] = useState("all"),
    [active, setActive] = useState(true),
    [organization, setOrganization] = useState<{
      id: string
      name: string
    } | null>(null),
    [area, setArea] = useState<LocationSummary | null>(null),
    [areaCountryChoice, setAreaCountryChoice] = useState<string | null>(null),
    [page, setPage] = useState(1),
    [endingFor, setEndingFor] = useState<Coordinator | null>(null)
  const canEndAssignments = access.can("coordinators.assignments.manage")
  const countries = useCountryOptions(true, type === "ADMINISTRATIVE_AREA")
  const areaCountry =
    areaCountryChoice ??
    countries.data?.find((item) => item.is_bhutan)?.id ??
    ""
  const term = useDebouncedValue(search.trim()),
    query = useCoordinators({
      search: term,
      assignment_type: type,
      active,
      account_status: accountStatus === "all" ? undefined : accountStatus,
      organization_id: organization?.id,
      administrative_area_id: area?.id,
      page,
      page_size: 20,
    }),
    counts = useStatusCounts(
      coordinatorKeys.all,
      `/api/v1/admin/coordinators/summary?active=${active}`
    )
  function changeType(next: string) {
    setType(next)
    setOrganization(null)
    setArea(null)
    setAreaCountryChoice(null)
    setPage(1)
  }
  function changeAccount(next: string) {
    setAccountStatus(next)
    setPage(1)
  }
  function clear() {
    setSearch("")
    setType("")
    setAccountStatus("all")
    setActive(true)
    setOrganization(null)
    setArea(null)
    setAreaCountryChoice(null)
    setPage(1)
  }
  const hasFilters = Boolean(
    [
      search.trim(),
      type,
      !active,
      accountStatus !== "all",
      organization?.id,
      area?.id,
    ].filter(Boolean).length || page > 1
  )
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
  return (
    <>
      <StatCards
        label="Coordinators by account and type"
        className="mb-6"
        pending={counts.isPending}
        cards={cards.map(({ filter, value, icon }) => {
          const account = filter === "account"
          const pressed = (account ? accountStatus : type) === value
          return {
            label:
              (account ? accountOptions : typeOptions).find(
                (option) => option.value === value
              )?.label ?? "",
            value: counts.data?.[value],
            icon,
            pressed,
            // One card at a time, so that the list matches its number.
            onPress: () => {
              changeType(!account && !pressed ? value : "")
              changeAccount(account && !pressed ? value : "all")
            },
          }
        })}
      />
      <FilterBar
        action={
          !showEmptyCreate &&
          access.can("coordinators.assignments.manage") && (
            <Button onClick={onAdd}>Add Coordinator</Button>
          )
        }
        activeCount={
          [
            search.trim(),
            type,
            !active,
            accountStatus !== "all",
            organization?.id,
            area?.id,
          ].filter(Boolean).length
        }
        onClear={clear}
        onRefresh={() => {
          void query.refetch()
          void counts.refetch()
        }}
        refreshing={query.isFetching}
        advanced={
          type === "ADMINISTRATIVE_AREA" || type === "ORGANIZATION" ? (
            <>
              {type === "ORGANIZATION" && (
                <OrganizationChoice
                  searchInDropdown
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
                  countryId={areaCountry}
                  onCountryChange={(next) => {
                    setAreaCountryChoice(next)
                    setPage(1)
                  }}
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
        primaryControl={
          <SearchField
            label="Search coordinators"
            value={search}
            onChange={(next) => {
              setSearch(next)
              setPage(1)
            }}
          />
        }
      >
        <Choice
          label="Coordinator type"
          value={type || "all"}
          onChange={(next) => changeType(next === "all" ? "" : next)}
          options={typeOptions}
        />
        <Choice
          label="Account status"
          value={accountStatus}
          onChange={changeAccount}
          options={accountOptions}
        />
        <Choice
          label="Assignment"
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
            access.can("coordinators.assignments.manage") && (
              <Button onClick={onAdd}>Add Coordinator</Button>
            )
          )
        }
        loading={query.isPending || search.trim() !== term}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
      >
        <RecordsTable
          headers={[
            "Coordinator",
            "Coordinator type",
            "Assigned to",
            active ? "Since" : "Period",
            ...(access.can("hours.read_others")
              ? ["Verified coordinator hours"]
              : []),
            "Actions",
          ]}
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
                <div className="flex min-w-0 flex-wrap items-center gap-2">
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
                  <AccountStatusNotice status={row.account_status} />
                </div>
              </TableCell>
              <TableCell>
                {[
                  ...new Set(
                    row.assignments?.map((item) =>
                      workflowLabel(item.assignment_type)
                    )
                  ),
                ].join(", ") || "—"}
              </TableCell>
              <TableCell>
                {row.assignments?.[0]?.target_name ?? "—"}
                {(row.assignments?.length ?? 0) > 1 && (
                  <span className="block text-xs text-muted-foreground">
                    and {row.assignments!.length - 1} more
                  </span>
                )}
              </TableCell>
              <TableCell>
                {formatDay(row.assignments?.[0]?.started_at)}
                {!active &&
                  row.assignments?.[0]?.ended_at &&
                  ` – ${formatDay(row.assignments[0].ended_at)}`}
              </TableCell>
              {access.can("hours.read_others") && (
                <TableCell>
                  {formatHours(row.verified_coordinator_hours)}
                </TableCell>
              )}
              <TableCell>
                <ActionMenu
                  name={row.full_name || row.username}
                  actions={[
                    { label: "View Profile", run: () => onView(row.id) },
                    ...(active && canEndAssignments
                      ? [
                          {
                            label: "End assignment",
                            run: () => setEndingFor(row),
                            destructive: true,
                          },
                        ]
                      : []),
                  ]}
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
      {canEndAssignments && endingFor && (
        <CoordinatorEndAssignment
          coordinator={endingFor}
          onClose={() => setEndingFor(null)}
        />
      )}
    </>
  )
}

function AssignmentTarget({ assignment }: { assignment: Assignment }) {
  return assignment.administrative_area_id ? (
    <LocationName id={assignment.administrative_area_id} />
  ) : (
    <OrganizationName id={assignment.organization_id} />
  )
}

function CoordinatorEndAssignment({
  coordinator,
  onClose,
}: {
  coordinator: Coordinator
  onClose: () => void
}) {
  const query = useCoordinator(coordinator.id)
  const [selectedId, setSelectedId] = useState("")
  const assignments = query.data
    ? [
        ...query.data.organization_assignments,
        ...query.data.administrative_area_assignments,
      ].filter((assignment) => assignment.is_active)
    : []
  const selected = assignments.find(
    (assignment) => assignment.id === selectedId
  )

  return (
    <EndAssignmentConfirmation
      assignment={query.isFetching || query.error ? undefined : selected}
      coordinatorName={coordinator.full_name || coordinator.username}
      onClose={onClose}
      renderAssignments={(pending) => (
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        >
          {assignments.length ? (
            <RadioGroup
              aria-label="Active assignments"
              disabled={pending}
              value={selected?.id ?? ""}
              onValueChange={setSelectedId}
              className="max-h-56 overflow-y-auto p-1"
            >
              {assignments.map((assignment) => (
                <div
                  key={assignment.id}
                  className="flex items-center gap-3 p-2"
                >
                  <RadioGroupItem
                    value={assignment.id}
                    aria-labelledby={`assignment-${assignment.id}`}
                  />
                  <div id={`assignment-${assignment.id}`} className="text-sm">
                    <AssignmentTarget assignment={assignment} />
                    <p className="text-xs text-muted-foreground">
                      Started {formatDate(assignment.started_at)}
                    </p>
                  </div>
                </div>
              ))}
            </RadioGroup>
          ) : (
            <p className="text-sm text-muted-foreground">
              No active assignments.
            </p>
          )}
        </QueryState>
      )}
    />
  )
}

function EndAssignmentConfirmation({
  assignment,
  coordinatorName,
  onClose,
  renderAssignments,
}: {
  assignment?: Assignment
  coordinatorName?: string
  onClose: () => void
  renderAssignments?: (pending: boolean) => React.ReactNode
}) {
  const mutation = useEndAssignment()
  return (
    <ReviewConfirmation
      withComment={false}
      title="End Coordinator Assignment"
      description={`${coordinatorName ? `Choose the active assignment to end for ${coordinatorName}. ` : ""}The coordinator loses access granted by the assignment, and its history is preserved.`}
      confirmLabel="End Assignment"
      destructive
      confirmDisabled={!assignment}
      pending={mutation.isPending}
      onConfirm={async () => {
        if (!assignment) throw new Error("Select an active assignment.")
        await mutation.mutateAsync({
          id: assignment.id,
          area: Boolean(assignment.administrative_area_id),
        })
      }}
      onCancel={onClose}
    >
      {renderAssignments?.(mutation.isPending)}
    </ReviewConfirmation>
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
          <RelatedPerson id={assignment.user_id} people={assignment.people} />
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
                  <AssignmentTarget key="target" assignment={assignment} />,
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
                people={assignment.people}
              />
            ) : (
              "â€”"
            ),
          ],
        ]}
      />
      <div className="flex flex-wrap gap-2">
        {assignment.is_active &&
          access.can("coordinators.assignments.manage") && (
            <Button variant="outline" onClick={() => setConfirm(true)}>
              End Assignment
            </Button>
          )}
        {assignment.is_active &&
          access.can("coordinators.assignments.manage") && (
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
            purpose="appoint-coordinator"
            label="New coordinator"
            value={replacementUser}
            onChange={setReplacementUser}
            disabled={replacement.isPending}
          />
        </ReviewConfirmation>
      )}
      {confirm && access.can("coordinators.assignments.manage") && (
        <EndAssignmentConfirmation
          assignment={assignment.is_active ? assignment : undefined}
          onClose={() => setConfirm(false)}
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
          >
            <section className="min-w-0" aria-label="Coordinator assignments">
              <ProfileSection title="Current assignments" icon={ClipboardList}>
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
                {pastAssignments.length > 0 && (
                  <Accordion className="mt-4 border-t">
                    <AccordionItem value="history">
                      <AccordionTrigger className="gap-2">
                        Past assignments ({pastAssignments.length})
                      </AccordionTrigger>
                      <AccordionContent className="[&_a]:no-underline">
                        <AssignmentHistory assignments={pastAssignments} />
                      </AccordionContent>
                    </AccordionItem>
                  </Accordion>
                )}
              </ProfileSection>
            </section>
          </StaffPortfolio>
        )}
      </QueryState>
    </section>
  )
}
function AssignmentHistory({ assignments }: { assignments: Assignment[] }) {
  const access = usePermissions()
  return (
    <ol className="divide-y divide-border">
      {assignments.map((assignment) => (
        <li
          key={assignment.id}
          className="@container min-w-0 space-y-3 py-3 first:pt-0 last:pb-0"
        >
          <div className="space-y-1">
            <div className="text-sm font-medium [overflow-wrap:anywhere]">
              <AssignmentTarget assignment={assignment} />
            </div>
            <p className="text-sm text-muted-foreground">
              {workflowLabel(
                assignment.administrative_area_id
                  ? "ADMINISTRATIVE_AREA"
                  : "ORGANIZATION"
              )}
            </p>
          </div>
          <dl className="grid gap-x-4 gap-y-2 text-sm @min-[20rem]:grid-cols-2 @min-[38rem]:grid-cols-[1fr_1fr_1fr_minmax(0,1.5fr)]">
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
            <div className="min-w-0">
              <dt className="text-muted-foreground">Assigned by</dt>
              <dd className="mt-1">
                {assignment.assigned_by_user_id ? (
                  <RelatedPerson
                    id={assignment.assigned_by_user_id}
                    people={assignment.people}
                  />
                ) : (
                  "â€”"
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
  const mutation = useAssignCoordinator(),
    [type, setType] = useState("ORGANIZATION"),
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
              { value: "ORGANIZATION", label: "Cluster Coordinator" },
              { value: "ADMINISTRATIVE_AREA", label: "Dzongkhag Coordinator" },
            ]}
            disabled={mutation.isPending}
          />
          <UserChoice
            purpose="appoint-coordinator"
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
