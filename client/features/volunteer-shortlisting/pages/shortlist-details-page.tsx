"use client"
import { useState } from "react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import {
  ArrowLeft,
  Plus,
  Minus,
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
  getShortlist,
  listCandidates,
  setShortlistStatus,
} from "../api/shortlists-api"
import { selectedMembers, toggleSelection } from "../lib/selection"
import { shortlistWorkspace, type ShortlistKind } from "../lib/routes"
import { useAssistantSession } from "@/features/assistant/components/assistant-session"
import type { VimoProposal } from "../components/find-with-vimo"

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
  const pathname = usePathname()
  const { setShortlistSearch } = useAssistantSession()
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
  const access = usePermissions()
  const canHours = access.can("hours.read")
  const canSkills = access.can("skills.read")
  const [skill, setSkill] = useState({ id: "", name: "" })
  const [minHours, setMinHours] = useState("")
  const [maxHours, setMaxHours] = useState("")
  const [search, setSearch] = useState(""),
    [view, setView] = useState("all"),
    [page, setPage] = useState(1),
    [selected, setSelected] = useState<Set<string>>(new Set())
  const [confirmation, setConfirmation] = useState<{
    action: "remove" | "archive" | "restore"
    ids?: string[]
  } | null>(null)
  const term = useDebouncedValue(search.trim())
  const minTerm = useDebouncedValue(minHours)
  const maxTerm = useDebouncedValue(maxHours)
  const validHours = (value: string) =>
    !value || (/^\d{1,7}(\.\d{1,2})?$/.test(value) && Number(value) <= 1000000)
  const hoursError =
    !validHours(minHours) || !validHours(maxHours)
      ? "Enter a number from 0 to 1,000,000 with up to two decimal places."
      : minHours && maxHours && Number(minHours) > Number(maxHours)
        ? "Minimum hours cannot exceed maximum hours."
        : ""
  const filtersSettling =
    search.trim() !== term ||
    minHours !== minTerm ||
    maxHours !== maxTerm ||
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
  if (kind === "coordinator" && assignmentType !== "all")
    params.set("assignment_type", assignmentType)
  if (canHours && minTerm && !hoursError) params.set("min_hours", minTerm)
  if (canHours && maxTerm && !hoursError) params.set("max_hours", maxTerm)
  const candidateKey = params.toString()
  const [selectionKey, setSelectionKey] = useState(candidateKey)
  if (selectionKey !== candidateKey) {
    setSelectionKey(candidateKey)
    setSelected(new Set())
  }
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
    enabled: !!detail.data && !detail.error && !filtersSettling,
  })
  const affected = [["management", "volunteer-shortlists", kind]] as const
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
  const pending = membership.isPending || status.isPending
  const rows = candidates.data?.data ?? []
  const added = selectedMembers(rows, selected, true),
    available = selectedMembers(rows, selected, false)
  const archived = detail.data?.status === "ARCHIVED"
  const hasFilters = Boolean(
    search.trim() ||
    view !== "all" ||
    assignmentType !== "all" ||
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
    setSearch("")
    setView("all")
    setSkill({ id: "", name: "" })
    setMinHours("")
    setMaxHours("")
    setPage(1)
    setSelected(new Set())
  }
  function applyVimoFilters(proposal: VimoProposal) {
    clear()
    setAssignmentType(proposal.assignmentType ?? "all")
    if (canSkills && proposal.skill) setSkill(proposal.skill)
    if (canHours) {
      setMinHours(proposal.minHours ?? "")
      setMaxHours(proposal.maxHours ?? "")
    }
  }
  async function add(ids: string[]) {
    await membership.mutateAsync({ ids, action: "add" })
    setSelected(new Set())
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
                  {archived && (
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
                  {archived ? (
                    <Button
                      variant="outline"
                      disabled={pending}
                      onClick={() => setConfirmation({ action: "restore" })}
                    >
                      Restore shortlist
                    </Button>
                  ) : (
                    <DropdownMenu>
                      <DropdownMenuTrigger
                        render={<Button variant="outline" disabled={pending} />}
                      >
                        Other actions <ChevronDown />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem
                          onClick={() => setConfirmation({ action: "archive" })}
                        >
                          Archive shortlist
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  )}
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
              {(kind === "coordinator" || canHours || canSkills) && (
                <Button
                  variant="outline"
                  disabled={pending}
                  onClick={() =>
                    setShortlistSearch({
                      pathname,
                      id,
                      kind,
                      onApply: applyVimoFilters,
                    })
                  }
                >
                  <Sparkles aria-hidden="true" />
                  Find with Vimo
                </Button>
              )}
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
                  skill.id,
                  minHours,
                  maxHours,
                ].filter(Boolean).length
              }
              advanced={
                (canSkills || canHours) && (
                  <>
                    {canSkills && (
                      <SkillPicker
                        catalog
                        optional
                        value={skill.id}
                        name={skill.name}
                        onChange={(id, name) => {
                          setSkill({ id, name })
                          setPage(1)
                          setSelected(new Set())
                        }}
                      />
                    )}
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
                                setSelected(new Set())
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
                                setSelected(new Set())
                              }}
                            />
                          </div>
                        </div>
                      </fieldset>
                    )}
                  </>
                )
              }
              onClear={clear}
              onRefresh={() => {
                setSelected(new Set())
                void detail.refetch()
                void candidates.refetch()
              }}
              refreshing={candidates.isFetching}
            >
              <SearchField
                label={`Search ${people}`}
                value={search}
                onChange={(v) => {
                  setSearch(v)
                  setPage(1)
                  setSelected(new Set())
                }}
              />
              <Choice
                label={`Show ${people}`}
                value={view}
                onChange={(v) => {
                  setView(v)
                  setPage(1)
                  setSelected(new Set())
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
                    setSelected(new Set())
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
            {!archived && selected.size > 0 && (
              <div className="mb-4 flex flex-wrap items-center gap-3 rounded-lg border border-border bg-card px-4 py-3">
                <p
                  className="mr-auto text-sm text-muted-foreground"
                  aria-live="polite"
                >
                  {selected.size} selected on this page
                </p>
                <Button
                  disabled={
                    !available.length ||
                    pending ||
                    candidates.isFetching ||
                    filtersSettling
                  }
                  onClick={() => void add(available).catch(() => undefined)}
                >
                  <Plus />
                  Add selected{available.length ? ` (${available.length})` : ""}
                </Button>
                <Button
                  variant="outline"
                  disabled={
                    !added.length ||
                    pending ||
                    candidates.isFetching ||
                    filtersSettling
                  }
                  onClick={() =>
                    setConfirmation({ action: "remove", ids: added })
                  }
                >
                  <Minus />
                  Remove selected{added.length ? ` (${added.length})` : ""}
                </Button>
              </div>
            )}
            {!hoursError && (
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
                          setSelected(new Set())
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
                    !archived ? (
                      <Checkbox
                        aria-label={`Select ${people} on this page`}
                        disabled={
                          pending ||
                          !rows.length ||
                          candidates.isFetching ||
                          filtersSettling
                        }
                        checked={
                          rows.length > 0 &&
                          rows.every((row) => selected.has(row.user_id))
                        }
                        indeterminate={
                          selected.size > 0 &&
                          !rows.every((row) => selected.has(row.user_id))
                        }
                        onCheckedChange={(checked) =>
                          setSelected(
                            checked
                              ? new Set(rows.map((row) => row.user_id))
                              : new Set()
                          )
                        }
                      />
                    ) : undefined
                  }
                >
                  {rows.map((row) => (
                    <TableRow key={row.user_id}>
                      <TableCell>
                        <div className="flex items-center gap-3">
                          {!archived && (
                            <Checkbox
                              aria-label={`Select ${row.name}`}
                              checked={selected.has(row.user_id)}
                              disabled={
                                pending ||
                                candidates.isFetching ||
                                filtersSettling
                              }
                              onCheckedChange={(checked) =>
                                setSelected((current) =>
                                  toggleSelection(current, row.user_id, checked)
                                )
                              }
                            />
                          )}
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
                        {archived ? (
                          <span className="text-muted-foreground">—</span>
                        ) : (
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={
                              archived ||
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
              : confirmation.action === "archive"
                ? "Archive shortlist"
                : "Restore shortlist"
          }
          description={
            confirmation.action === "remove"
              ? `Remove ${confirmation.ids?.length ?? 0} ${confirmation.ids?.length === 1 ? person : people} from this shortlist?`
              : confirmation.action === "archive"
                ? "Archive this shortlist? It will be read-only and can be restored later."
                : "Restore this shortlist so you can make changes?"
          }
          withComment={false}
          confirmLabel={
            confirmation.action === "remove"
              ? "Remove"
              : confirmation.action === "archive"
                ? "Archive"
                : "Restore"
          }
          pending={pending}
          onCancel={() => setConfirmation(null)}
          onConfirm={async () => {
            if (confirmation.action === "remove") {
              await membership.mutateAsync({
                ids: confirmation.ids!,
                action: "remove",
              })
              setSelected(new Set())
            } else await status.mutateAsync(confirmation.action)
          }}
        />
      )}
    </main>
  )
}
