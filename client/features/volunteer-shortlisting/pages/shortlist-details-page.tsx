"use client"
import { useState } from "react"
import {
  useMutation as useDirectMutation,
  useQueryClient,
} from "@tanstack/react-query"
import { ApiError } from "@/lib/api/http"
import Link from "next/link"
import { useRouter } from "next/navigation"
import {
  ArrowLeft,
  ClipboardList,
  ChevronDown,
  UsersRound,
  Sparkles,
} from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { SkillPicker } from "@/features/portfolio-records/components/skill-picker"
import { QualificationPicker } from "@/features/portfolios/components/qualification-picker"
import { OrganizationChoice } from "@/features/management/components/management-selectors"
import { VolunteerLocationChoice } from "@/features/volunteers/components/volunteer-location-choice"
import {
  ageRangeError,
  hoursRangeError,
} from "@/features/volunteers/lib/person-filter-ranges"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import type { LocationSummary } from "@/features/locations/types"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  useManagementQuery as useQuery,
  useManagementMutation as useMutation,
} from "@/features/management/hooks/use-management-mutation"
import {
  QueryState,
  FilterBar,
  SearchField,
  Choice,
  RecordsTable,
  TableRow,
  TableCell,
  ManagementPagination,
  ReviewConfirmation,
  Person,
} from "@/features/management/components/workflow-ui"
import {
  changeMembers,
  deleteShortlist,
  getShortlist,
  listCandidates,
  setShortlistStatus,
} from "../api/shortlists-api"
import { shortlistWorkspace, type ShortlistKind } from "../lib/routes"
import { useAssistantSession } from "@/features/assistant/components/assistant-session"
import { AutoSelection, SelectionReport } from "../components/auto-selection"
import type { SelectionRun } from "../types"

export function ShortlistDetailsPage({
  id,
  kind = "volunteer",
}: {
  id: string
  kind?: ShortlistKind
}) {
  return (
    <PermissionGate
      permissions={shortlistWorkspace(kind).permissions}
      mode="any"
    >
      <Details key={`${kind}:${id}`} id={id} kind={kind} />
    </PermissionGate>
  )
}
function Details({ id, kind }: { id: string; kind: ShortlistKind }) {
  const { setOpenAssistant, setShortlistContext } = useAssistantSession()
  const {
    detailBase: shortlistDetailBase,
    listRoute: shortlistListRoute,
    people,
    person,
  } = shortlistWorkspace(kind)
  const hoursLabel =
    kind === "coordinator"
      ? "Verified coordinator hours"
      : "Verified participation hours"
  const [assignmentType, setAssignmentType] = useState("all")
  const router = useRouter()
  const queryClient = useQueryClient()
  const [completedSelection, setCompletedSelection] =
    useState<SelectionRun | null>(null)
  const access = usePermissions()
  const canHours = access.can("hours.read")
  const canSkills = access.can("skills.read")
  const canFilterOrganization =
    kind === "volunteer" &&
    access.can(["organizations.read", "organizations.read_scoped"], "any")
  const [countryChoice, setCountryChoice] = useState<string | null>(null)
  const countries = useCountryOptions(false)
  const country =
    countryChoice ?? countries.data?.find((item) => item.is_bhutan)?.id ?? ""
  const [location, setLocation] = useState<LocationSummary | null>(null)
  const [organization, setOrganization] = useState<{
    id: string
    name: string
  } | null>(null)
  const [skill, setSkill] = useState({ id: "", name: "" })
  const [qualification, setQualification] = useState({ id: "", name: "" })
  const [minAge, setMinAge] = useState("")
  const [maxAge, setMaxAge] = useState("")
  const [minHours, setMinHours] = useState("")
  const [maxHours, setMaxHours] = useState("")
  const [search, setSearch] = useState(""),
    [view, setView] = useState("all"),
    [page, setPage] = useState(1)
  const [confirmation, setConfirmation] = useState<{
    action: "remove" | "archive" | "restore" | "delete"
    ids?: string[]
  } | null>(null)
  const term = useDebouncedValue(search.trim())
  const minTerm = useDebouncedValue(minHours)
  const maxTerm = useDebouncedValue(maxHours)
  const minAgeTerm = useDebouncedValue(minAge)
  const maxAgeTerm = useDebouncedValue(maxAge)
  const ageError = ageRangeError(minAge, maxAge)
  const hoursError = hoursRangeError(minHours, maxHours)
  const filtersSettling =
    search.trim() !== term ||
    minHours !== minTerm ||
    maxHours !== maxTerm ||
    minAge !== minAgeTerm ||
    maxAge !== maxAgeTerm ||
    !!ageError ||
    !!hoursError
  const detail = useQuery({
    queryKey: ["management", "volunteer-shortlists", kind, "detail", id],
    queryFn: ({ signal }) => getShortlist(id, signal, kind),
  })
  const params = new URLSearchParams({
    search: term,
    view,
    page: String(page),
    page_size: "20",
  })
  if (canSkills && skill.id) params.set("skill_id", skill.id)
  if (qualification.id) params.set("qualification_id", qualification.id)
  if (minAgeTerm && !ageError) params.set("min_age", minAgeTerm)
  if (maxAgeTerm && !ageError) params.set("max_age", maxAgeTerm)
  if (country) params.set("country_id", country)
  if (location) params.set("location_id", location.id)
  if (canFilterOrganization && organization)
    params.set("organization_id", organization.id)
  if (kind === "coordinator" && assignmentType !== "all")
    params.set("assignment_type", assignmentType)
  if (canHours && minTerm && !hoursError) params.set("min_hours", minTerm)
  if (canHours && maxTerm && !hoursError) params.set("max_hours", maxTerm)
  const candidates = useQuery({
    queryKey: [
      "management",
      "volunteer-shortlists",
      kind,
      "candidates",
      id,
      params.toString(),
    ],
    queryFn: ({ signal }) => listCandidates(id, params, signal, kind),
    enabled:
      !!detail.data &&
      !detail.error &&
      !filtersSettling &&
      (countryChoice !== null || !countries.isPending),
  })
  const affected = [["management", "volunteer-shortlists"]] as const
  const membership = useMutation(
    async ({ ids, action }: { ids: string[]; action: "add" | "remove" }) =>
      changeMembers(id, detail.data!.version, ids, action, kind),
    affected
  )
  const status = useMutation(
    async (action: "archive" | "restore") =>
      setShortlistStatus(id, detail.data!.version, action, kind),
    affected
  )
  const deletion = useDirectMutation({
    mutationFn: async () => deleteShortlist(id, detail.data!.version, kind),
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: affected[0],
        refetchType: "none",
      }),
    onError: (error) => {
      if (error instanceof ApiError && [403, 404, 409].includes(error.status))
        void queryClient.invalidateQueries({ queryKey: affected[0] })
    },
  })
  const pending = membership.isPending || status.isPending || deletion.isPending
  const rows = candidates.data?.data ?? []
  const added = rows.filter((row) => row.shortlisted).map((row) => row.user_id)
  const available = rows
    .filter((row) => !row.shortlisted)
    .map((row) => row.user_id)
  const archived = detail.data?.status === "ARCHIVED"
  const selection = detail.data?.selection ?? completedSelection
  const membershipLocked = archived
  const canAutoSelect = kind === "volunteer" && !archived
  const selectionCriteria = Object.fromEntries(
    Array.from(params).filter(([key]) =>
      [
        "skill_id",
        "country_id",
        "location_id",
        "organization_id",
        "qualification_id",
        "min_age",
        "max_age",
        "min_hours",
        "max_hours",
      ].includes(key)
    )
  )
  const catalogLabels: Record<string, string | undefined> = {
    country_id: countries.data?.find((item) => item.id === country)?.name,
    location_id: location?.name,
    organization_id: organization?.name,
    qualification_id: qualification.name,
    skill_id: skill.name,
  }
  const selectionLabels = Object.fromEntries(
    Object.entries(selectionCriteria).map(([key, value]) => [
      key,
      catalogLabels[key] || value,
    ])
  )
  const hasFilters = Boolean(
    search.trim() ||
    view !== "all" ||
    assignmentType !== "all" ||
    country ||
    location ||
    organization ||
    qualification.id ||
    minAge ||
    maxAge ||
    skill.id ||
    minHours ||
    maxHours
  )
  if (
    candidates.isSuccess &&
    page > Math.max(1, candidates.data.meta.total_pages)
  ) {
    setPage(Math.max(1, candidates.data.meta.total_pages))
  }
  function clear() {
    setAssignmentType("all")
    setCountryChoice("")
    setLocation(null)
    setOrganization(null)
    setQualification({ id: "", name: "" })
    setMinAge("")
    setMaxAge("")
    setSearch("")
    setView("all")
    setSkill({ id: "", name: "" })
    setMinHours("")
    setMaxHours("")
    setPage(1)
  }
  function applySelectionResult(result: SelectionRun) {
    setCompletedSelection(result)
    void queryClient.invalidateQueries({ queryKey: affected[0] })
  }
  async function add(ids: string[]) {
    await membership.mutateAsync({ ids, action: "add" })
  }
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        className="mb-6"
        disabled={pending}
        onClick={() => router.push(shortlistListRoute)}
      >
        <ArrowLeft />
        Back to shortlists
      </Button>
      <div className="mb-6 min-w-0">
        <PageTitle icon={ClipboardList}>
          {detail.data?.name ?? "Shortlist"}
        </PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Review {person} profiles and manage this shortlist.
        </p>
      </div>
      <QueryState
        loading={detail.isPending}
        error={detail.error}
        retry={() => void detail.refetch()}
      >
        {detail.data && (
          <>
            <section
              className="mb-8 rounded-lg border border-border bg-card p-5 sm:p-6"
              aria-label="Shortlist details"
            >
              <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 space-y-3">
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                    <StatusBadge>
                      {archived ? "Archived" : "Active"}
                    </StatusBadge>
                    <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
                      <UsersRound aria-hidden="true" className="size-4" />
                      {detail.data.volunteer_count} shortlisted{" "}
                      {detail.data.volunteer_count === 1 ? person : people} in
                      your current scope
                    </p>
                  </div>
                  {detail.data.purpose && (
                    <p className="max-w-3xl text-sm leading-6 whitespace-pre-line text-muted-foreground">
                      {detail.data.purpose}
                    </p>
                  )}
                  {kind === "volunteer" && (
                    <SelectionReport id={id} version={detail.data.version} />
                  )}
                  {archived && !selection && (
                    <p role="status" className="text-sm text-muted-foreground">
                      This shortlist is read-only. Restore it to add or remove
                      {people}.
                    </p>
                  )}
                </div>
                <div className="flex shrink-0 flex-wrap gap-2">
                  {!archived && (
                    <Button
                      variant="outline"
                      nativeButton={false}
                      render={
                        <Link href={`${shortlistDetailBase}/${id}/edit`} />
                      }
                    >
                      Edit details
                    </Button>
                  )}
                  {archived && (
                    <Button
                      variant="outline"
                      disabled={pending}
                      onClick={() => setConfirmation({ action: "restore" })}
                    >
                      Restore shortlist
                    </Button>
                  )}
                  <DropdownMenu>
                    <DropdownMenuTrigger
                      render={<Button variant="outline" disabled={pending} />}
                    >
                      Other actions <ChevronDown />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      {!archived && (
                        <DropdownMenuItem
                          onClick={() => setConfirmation({ action: "archive" })}
                        >
                          Archive shortlist
                        </DropdownMenuItem>
                      )}
                      <DropdownMenuItem
                        className="text-destructive"
                        onClick={() => setConfirmation({ action: "delete" })}
                      >
                        Delete shortlist
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              </div>
            </section>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold">Find {people}</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Search and filter {people} in your current scope, then review
                  their profiles.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {(kind === "coordinator" ||
                  canHours ||
                  canSkills ||
                  canAutoSelect ||
                  selection) && (
                  <Button
                    variant="outline"
                    disabled={pending}
                    onClick={() => {
                      setShortlistContext(kind === "volunteer" ? id : null)
                      setOpenAssistant(true)
                    }}
                  >
                    <Sparkles aria-hidden="true" />
                    Find with Vimo
                  </Button>
                )}
                {canAutoSelect && (
                  <AutoSelection
                    id={id}
                    version={detail.data.version}
                    previousRunId={selection?.id}
                    allowEvidenceRanking={canHours}
                    criteria={selectionCriteria}
                    criteriaLabels={selectionLabels}
                    disabled={
                      pending ||
                      filtersSettling ||
                      (countryChoice === null && countries.isPending)
                    }
                    onApplied={applySelectionResult}
                  />
                )}
              </div>
            </div>
            {(skill.name ||
              minHours ||
              maxHours ||
              assignmentType !== "all") && (
              <p
                className="mb-3 text-sm text-muted-foreground"
                aria-live="polite"
              >
                Matching{" "}
                {[
                  assignmentType !== "all" &&
                    (assignmentType === "ORGANIZATION"
                      ? "cluster coordinators"
                      : "dzongkhag coordinators"),
                  skill.name && `verified ${skill.name}`,
                  minHours &&
                    `at least ${minHours} ${hoursLabel.toLowerCase()}`,
                  maxHours && `at most ${maxHours} ${hoursLabel.toLowerCase()}`,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            )}
            <FilterBar
              activeCount={
                [
                  search.trim(),
                  view !== "all",
                  assignmentType !== "all",
                  country,
                  location?.id,
                  organization?.id,
                  qualification.id,
                  minAge,
                  maxAge,
                  skill.id,
                  minHours,
                  maxHours,
                ].filter(Boolean).length
              }
              advanced={
                <>
                  <div className="min-w-0 space-y-2">
                    <Label htmlFor="shortlist-country">Current country</Label>
                    <Select
                      value={country || "__all__"}
                      onValueChange={(value) => {
                        setCountryChoice(
                          value === "__all__" ? "" : (value ?? "")
                        )
                        setLocation(null)
                        setPage(1)
                      }}
                    >
                      <SelectTrigger
                        id="shortlist-country"
                        className="w-full min-w-0 bg-card"
                        disabled={countries.isPending || countries.isError}
                      >
                        <SelectValue>
                          {country
                            ? (countries.data?.find(
                                (item) => item.id === country
                              )?.name ?? "Select a country")
                            : "All countries"}
                        </SelectValue>
                      </SelectTrigger>
                      <SelectContent
                        searchable
                        className="max-w-[calc(100vw-2rem)]"
                      >
                        {[
                          { id: "__all__", name: "All countries" },
                          ...(countries.data ?? []),
                        ].map((item) => (
                          <SelectItem key={item.id} value={item.id}>
                            {item.name}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <QueryState
                      error={countries.error}
                      retry={() => void countries.refetch()}
                    />
                  </div>
                  <VolunteerLocationChoice
                    countryId={country}
                    value={location}
                    onChange={(value) => {
                      setLocation(value)
                      setPage(1)
                    }}
                  />
                  {canFilterOrganization && (
                    <div className="min-w-0 lg:col-span-2">
                      <OrganizationChoice
                        searchInDropdown
                        value={organization}
                        onChange={(value) => {
                          setOrganization(value)
                          setPage(1)
                        }}
                      />
                    </div>
                  )}
                  <QualificationPicker
                    filter
                    value={qualification.id}
                    valueName={qualification.name}
                    onChange={(id, name) => {
                      setQualification({ id, name })
                      setPage(1)
                    }}
                  />
                  {canSkills && (
                    <SkillPicker
                      catalog
                      optional
                      value={skill.id}
                      name={skill.name}
                      onChange={(id, name) => {
                        setSkill({ id, name })
                        setPage(1)
                      }}
                    />
                  )}
                  <fieldset className="min-w-0 space-y-2">
                    <legend className="mb-2 text-sm font-medium">Age</legend>
                    <div className="grid grid-cols-2 gap-3">
                      <Input
                        aria-label="Minimum age"
                        type="number"
                        min="0"
                        max="120"
                        step="1"
                        placeholder="Minimum age"
                        value={minAge}
                        aria-invalid={!!ageError}
                        aria-describedby={
                          ageError ? "age-filter-error" : undefined
                        }
                        onChange={(event) => {
                          setMinAge(event.target.value)
                          setPage(1)
                        }}
                      />
                      <Input
                        aria-label="Maximum age"
                        type="number"
                        min="0"
                        max="120"
                        step="1"
                        placeholder="Maximum age"
                        value={maxAge}
                        aria-invalid={!!ageError}
                        aria-describedby={
                          ageError ? "age-filter-error" : undefined
                        }
                        onChange={(event) => {
                          setMaxAge(event.target.value)
                          setPage(1)
                        }}
                      />
                    </div>
                  </fieldset>
                  {canHours && (
                    <fieldset className="min-w-0 space-y-2">
                      <legend className="mb-2 text-sm font-medium">
                        {hoursLabel}
                      </legend>
                      <div className="grid grid-cols-2 gap-3">
                        <div className="space-y-2">
                          <Label htmlFor="min-hours" className="sr-only">
                            Minimum
                          </Label>
                          <Input
                            id="min-hours"
                            type="number"
                            min="0"
                            max="1000000"
                            step="0.01"
                            placeholder="Minimum hours"
                            value={minHours}
                            aria-invalid={!!hoursError}
                            aria-describedby={
                              hoursError ? "hours-filter-error" : undefined
                            }
                            onChange={(e) => {
                              setMinHours(e.target.value)
                              setPage(1)
                            }}
                          />
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="max-hours" className="sr-only">
                            Maximum
                          </Label>
                          <Input
                            id="max-hours"
                            type="number"
                            min="0"
                            max="1000000"
                            step="0.01"
                            placeholder="Maximum hours"
                            value={maxHours}
                            aria-invalid={!!hoursError}
                            aria-describedby={
                              hoursError ? "hours-filter-error" : undefined
                            }
                            onChange={(e) => {
                              setMaxHours(e.target.value)
                              setPage(1)
                            }}
                          />
                        </div>
                      </div>
                    </fieldset>
                  )}
                </>
              }
              onClear={clear}
              onRefresh={() => {
                void detail.refetch()
                void candidates.refetch()
              }}
              refreshing={candidates.isFetching}
              primaryControl={
                <SearchField
                  label={`Search ${people}`}
                  value={search}
                  onChange={(v) => {
                    setSearch(v)
                    setPage(1)
                  }}
                />
              }
            >
              <Choice
                label={`Show ${people}`}
                value={view}
                onChange={(v) => {
                  setView(v)
                  setPage(1)
                }}
                options={[
                  { value: "all", label: `All ${people}` },
                  { value: "shortlisted", label: "Shortlisted only" },
                  { value: "available", label: "Not shortlisted" },
                ]}
              />
              {kind === "coordinator" && (
                <Choice
                  label="Appointment type"
                  value={assignmentType}
                  onChange={(value) => {
                    setAssignmentType(value)
                    setPage(1)
                  }}
                  options={[
                    { value: "all", label: "All appointment types" },
                    { value: "ORGANIZATION", label: "Cluster coordinators" },
                    {
                      value: "ADMINISTRATIVE_AREA",
                      label: "Dzongkhag coordinators",
                    },
                  ]}
                />
              )}
            </FilterBar>
            {hoursError && (
              <p
                id="hours-filter-error"
                role="alert"
                className="mb-4 text-sm text-destructive"
              >
                {hoursError} Open Filters to update the hours range.
              </p>
            )}
            {ageError && (
              <p
                id="age-filter-error"
                role="alert"
                className="mb-4 text-sm text-destructive"
              >
                {ageError} Open Filters to update the age range.
              </p>
            )}
            {!hoursError && !ageError && (
              <QueryState
                loading={candidates.isPending || filtersSettling}
                error={candidates.error}
                retry={() => void candidates.refetch()}
                empty={!rows.length}
                emptyIcon={ClipboardList}
                emptyTitle={`No matching ${people}`}
                emptyMessage={
                  hasFilters
                    ? "Try adjusting or clearing your filters."
                    : `There are no active ${people} in your current scope.`
                }
                emptyAction={
                  hasFilters ? (
                    <Button variant="outline" onClick={clear}>
                      Clear filters
                    </Button>
                  ) : undefined
                }
              >
                <RecordsTable
                  footer={
                    candidates.data && (
                      <ManagementPagination
                        page={page}
                        pageSize={20}
                        totalItems={candidates.data.meta.total_items}
                        onPageChange={(next) => {
                          setPage(next)
                        }}
                      />
                    )
                  }
                  headers={[
                    kind === "coordinator" ? "Coordinator" : "Volunteer",
                    "Location",
                    ...(canHours ? [hoursLabel] : []),
                    "Shortlist status",
                    "Actions",
                  ]}
                  selection={
                    <Checkbox
                      aria-label={`Shortlist ${people} on this page`}
                      disabled={
                        membershipLocked ||
                        pending ||
                        !rows.length ||
                        candidates.isFetching ||
                        filtersSettling
                      }
                      checked={rows.length > 0 && added.length === rows.length}
                      indeterminate={added.length > 0 && available.length > 0}
                      onCheckedChange={(checked) => {
                        if (checked && available.length)
                          void add(available).catch(() => undefined)
                        else if (!checked && added.length)
                          setConfirmation({ action: "remove", ids: added })
                      }}
                    />
                  }
                >
                  {rows.map((row) => (
                    <TableRow key={row.user_id}>
                      <TableCell>
                        <div className="flex items-center gap-3">
                          <Checkbox
                            aria-label={`Shortlist ${row.name}`}
                            checked={row.shortlisted}
                            disabled={
                              membershipLocked ||
                              pending ||
                              candidates.isFetching ||
                              filtersSettling
                            }
                            onCheckedChange={(checked) => {
                              if (checked && !row.shortlisted)
                                void add([row.user_id]).catch(() => undefined)
                              else if (!checked && row.shortlisted)
                                setConfirmation({
                                  action: "remove",
                                  ids: [row.user_id],
                                })
                            }}
                          />
                          <Link
                            className="min-w-0 rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                            href={`/dashboard/${people}/${encodeURIComponent(row.user_id)}`}
                            aria-label={`View ${row.name}'s profile`}
                          >
                            <Person
                              name={row.name}
                              email={`@${row.username}`}
                            />
                          </Link>
                        </div>
                        {!filtersSettling &&
                          (params.has("skill_id") ||
                            params.has("assignment_type")) && (
                            <p className="mt-1 text-xs text-muted-foreground">
                              Matches:{" "}
                              {[
                                params.has("assignment_type") &&
                                  (assignmentType === "ORGANIZATION"
                                    ? "Current cluster appointment"
                                    : "Current dzongkhag appointment"),
                                params.has("skill_id") &&
                                  `Verified ${skill.name}`,
                              ]
                                .filter(Boolean)
                                .join(" · ")}
                            </p>
                          )}
                      </TableCell>
                      <TableCell>{row.location || "—"}</TableCell>
                      {canHours && (
                        <TableCell>
                          {(kind === "coordinator"
                            ? row.verified_coordinator_hours
                            : row.verified_participation_hours) ?? "—"}
                        </TableCell>
                      )}
                      <TableCell>
                        <StatusBadge>
                          {row.shortlisted ? "Shortlisted" : "Not shortlisted"}
                        </StatusBadge>
                      </TableCell>
                      <TableCell>
                        {membershipLocked ? (
                          <span className="text-muted-foreground">—</span>
                        ) : (
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={
                              membershipLocked ||
                              pending ||
                              candidates.isFetching ||
                              filtersSettling
                            }
                            aria-label={`${row.shortlisted ? "Remove" : "Shortlist"} ${row.name}`}
                            onClick={() =>
                              row.shortlisted
                                ? setConfirmation({
                                    action: "remove",
                                    ids: [row.user_id],
                                  })
                                : void add([row.user_id]).catch(() => undefined)
                            }
                          >
                            {row.shortlisted ? "Remove" : "Shortlist"}
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </RecordsTable>
              </QueryState>
            )}
            <p className="mt-4 text-xs text-muted-foreground">
              {kind === "coordinator"
                ? "Only coordinators with current appointments are shown. Shortlisting does not change appointments or assign events."
                : "Only active, enrolled volunteers in your current scope are shown. Shortlisting does not register volunteers or confirm event eligibility."}
            </p>
          </>
        )}
      </QueryState>
      {confirmation && (
        <ReviewConfirmation
          title={
            confirmation.action === "remove"
              ? "Remove from shortlist"
              : confirmation.action === "delete"
                ? "Delete shortlist"
                : confirmation.action === "archive"
                  ? "Archive shortlist"
                  : "Restore shortlist"
          }
          description={
            confirmation.action === "remove"
              ? `Remove ${confirmation.ids?.length ?? 0} ${confirmation.ids?.length === 1 ? person : people} from this shortlist?`
              : confirmation.action === "delete"
                ? "Permanently delete this shortlist and its saved selections? This cannot be undone."
                : confirmation.action === "archive"
                  ? "Archive this shortlist? It will be read-only and can be restored later."
                  : "Restore this shortlist so you can make changes?"
          }
          withComment={false}
          confirmLabel={
            confirmation.action === "remove"
              ? "Remove"
              : confirmation.action === "delete"
                ? "Delete shortlist"
                : confirmation.action === "archive"
                  ? "Archive"
                  : "Restore"
          }
          pending={pending}
          destructive={
            confirmation.action === "delete" || confirmation.action === "remove"
          }
          onCancel={() => setConfirmation(null)}
          onConfirm={async () => {
            if (confirmation.action === "remove") {
              await membership.mutateAsync({
                ids: confirmation.ids!,
                action: "remove",
              })
            } else if (confirmation.action === "delete") {
              await deletion.mutateAsync()
              router.push(shortlistListRoute)
            } else await status.mutateAsync(confirmation.action)
          }}
        />
      )}
    </main>
  )
}
