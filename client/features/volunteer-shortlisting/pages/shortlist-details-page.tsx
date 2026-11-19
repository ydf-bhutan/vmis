"use client"
import { useEffect, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { ArrowLeft, Plus, Minus, ClipboardList } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { StatusBadge } from "@/components/ui/status-badge"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  useManagementQuery as useQuery,
  useManagementMutation as useMutation,
} from "@/features/management/hooks/use-management-mutation"
import {
  ManagementPage,
  QueryState,
  FilterBar,
  SearchField,
  Choice,
  RecordsTable,
  TableRow,
  TableCell,
  ManagementPagination,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import {
  changeMembers,
  getShortlist,
  listCandidates,
  setShortlistStatus,
} from "../api/shortlists-api"
import { selectedMembers, toggleSelection } from "../lib/selection"
import { baseRoute, shortlistPermissions } from "./shortlisting-page"

export function ShortlistDetailsPage({ id }: { id: string }) {
  return (
    <PermissionGate permissions={shortlistPermissions} mode="any">
      <Details id={id} />
    </PermissionGate>
  )
}
function Details({ id }: { id: string }) {
  const router = useRouter()
  const [search, setSearch] = useState(""),
    [view, setView] = useState("all"),
    [page, setPage] = useState(1),
    [selected, setSelected] = useState<Set<string>>(new Set())
  const [confirmation, setConfirmation] = useState<{
    action: "remove" | "archive" | "restore"
    ids?: string[]
  } | null>(null)
  const term = useDebouncedValue(search.trim())
  const detail = useQuery({
    queryKey: ["management", "volunteer-shortlists", "detail", id],
    queryFn: ({ signal }) => getShortlist(id, signal),
  })
  const params = new URLSearchParams({
    search: term,
    view,
    page: String(page),
    page_size: "20",
  })
  const candidateKey = params.toString()
  useEffect(() => {
    setSelected(new Set())
  }, [id, candidateKey])
  const candidates = useQuery({
    queryKey: [
      "management",
      "volunteer-shortlists",
      "candidates",
      id,
      params.toString(),
    ],
    queryFn: ({ signal }) => listCandidates(id, params, signal),
    enabled: !!detail.data && !detail.error,
  })
  const affected = [["management", "volunteer-shortlists"]] as const
  const membership = useMutation(
    async ({ ids, action }: { ids: string[]; action: "add" | "remove" }) =>
      changeMembers(id, detail.data!.version, ids, action),
    affected
  )
  const status = useMutation(
    async (action: "archive" | "restore") =>
      setShortlistStatus(id, detail.data!.version, action),
    affected
  )
  const pending = membership.isPending || status.isPending
  const rows = candidates.data?.data ?? []
  const added = selectedMembers(rows, selected, true),
    available = selectedMembers(rows, selected, false)
  const archived = detail.data?.status === "ARCHIVED"
  useEffect(() => {
    if (
      candidates.isSuccess &&
      page > Math.max(1, candidates.data.meta.total_pages)
    ) {
      setPage(Math.max(1, candidates.data.meta.total_pages))
      setSelected(new Set())
    }
  }, [candidates.isSuccess, candidates.data?.meta.total_pages, page])
  function clear() {
    setSearch("")
    setView("all")
    setPage(1)
    setSelected(new Set())
  }
  async function add(ids: string[]) {
    await membership.mutateAsync({ ids, action: "add" })
    setSelected(new Set())
  }
  return (
    <ManagementPage
      title={detail.data?.name ?? "Volunteer shortlist"}
      description="Review profiles and choose volunteers for this shortlist. Selection does not confirm event eligibility or register volunteers."
    >
      <Button
        variant="outline"
        className="mb-5"
        disabled={pending}
        onClick={() => router.push(baseRoute)}
      >
        <ArrowLeft />
        Back to shortlists
      </Button>
      <QueryState
        loading={detail.isPending}
        error={detail.error}
        retry={() => void detail.refetch()}
      >
        {detail.data && (
          <>
            <section
              className="mb-5 space-y-4 rounded-lg border border-border bg-card p-4 sm:p-5"
              aria-label="Shortlist details"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-3">
                  <StatusBadge>{archived ? "Archived" : "Active"}</StatusBadge>
                  <p className="text-sm text-muted-foreground">
                    {detail.data.volunteer_count} shortlisted{" "}
                    {detail.data.volunteer_count === 1
                      ? "volunteer"
                      : "volunteers"}{" "}
                    in your current scope
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {!archived && (
                    <Button
                      variant="outline"
                      nativeButton={false}
                      render={<Link href={`${baseRoute}/${id}/edit`} />}
                    >
                      Edit details
                    </Button>
                  )}
                  <Button
                    variant="outline"
                    disabled={pending}
                    onClick={() =>
                      setConfirmation({
                        action: archived ? "restore" : "archive",
                      })
                    }
                  >
                    {archived ? "Restore shortlist" : "Archive shortlist"}
                  </Button>
                </div>
              </div>
              <p className="whitespace-pre-line text-sm leading-7 text-muted-foreground">
                {detail.data.purpose || "No purpose or notes added yet."}
              </p>
              {archived && (
                <p role="status" className="text-sm">
                  This shortlist is read-only. Restore it to add or remove
                  volunteers.
                </p>
              )}
            </section>
            <FilterBar
              activeCount={
                [search.trim(), view !== "all"].filter(Boolean).length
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
                label="Search volunteers"
                value={search}
                onChange={(v) => {
                  setSearch(v)
                  setPage(1)
                  setSelected(new Set())
                }}
              />
              <Choice
                label="Show volunteers"
                value={view}
                onChange={(v) => {
                  setView(v)
                  setPage(1)
                  setSelected(new Set())
                }}
                options={[
                  { value: "all", label: "All volunteers" },
                  { value: "shortlisted", label: "Shortlisted only" },
                  { value: "available", label: "Not shortlisted" },
                ]}
              />
            </FilterBar>
            {!archived && (
              <div className="mb-4 flex flex-wrap items-center gap-3 rounded-lg border border-border bg-card px-4 py-3">
                <p
                  className="mr-auto text-sm text-muted-foreground"
                  aria-live="polite"
                >
                  {selected.size} selected on this page
                </p>
                <Button
                  disabled={
                    !available.length || pending || candidates.isFetching
                  }
                  onClick={() => void add(available).catch(() => undefined)}
                >
                  <Plus />
                  Add selected{available.length ? ` (${available.length})` : ""}
                </Button>
                <Button
                  variant="outline"
                  disabled={!added.length || pending || candidates.isFetching}
                  onClick={() =>
                    setConfirmation({ action: "remove", ids: added })
                  }
                >
                  <Minus />
                  Remove selected{added.length ? ` (${added.length})` : ""}
                </Button>
              </div>
            )}
            <QueryState
              loading={candidates.isPending}
              error={candidates.error}
              retry={() => void candidates.refetch()}
              empty={!rows.length}
              emptyIcon={ClipboardList}
              emptyTitle={
                view === "shortlisted"
                  ? "No shortlisted volunteers"
                  : "No matching volunteers"
              }
              emptyMessage={
                view === "shortlisted"
                  ? "Choose All volunteers to find and add people to this shortlist."
                  : "Only active volunteers within your current permitted scope are available. Try clearing your filters."
              }
            >
              <RecordsTable
                headers={[
                  "Volunteer",
                  "Username",
                  "Location",
                  "Shortlist status",
                  "Actions",
                ]}
                selection={
                  !archived ? (
                    <Checkbox
                      aria-label="Select volunteers on this page"
                      disabled={
                        pending || !rows.length || candidates.isFetching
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
                            disabled={pending || candidates.isFetching}
                            onCheckedChange={(checked) =>
                              setSelected((current) =>
                                toggleSelection(current, row.user_id, checked)
                              )
                            }
                          />
                        )}
                        <Button
                          variant="link"
                          nativeButton={false}
                          render={
                            <Link
                              href={`/dashboard/volunteers/${encodeURIComponent(row.user_id)}`}
                            />
                          }
                        >
                          {row.name}
                        </Button>
                      </div>
                    </TableCell>
                    <TableCell>{row.username}</TableCell>
                    <TableCell>{row.location || "—"}</TableCell>
                    <TableCell>
                      <StatusBadge>
                        {row.shortlisted ? "Shortlisted" : "Not shortlisted"}
                      </StatusBadge>
                    </TableCell>
                    <TableCell>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={archived || pending || candidates.isFetching}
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
                    </TableCell>
                  </TableRow>
                ))}
              </RecordsTable>
            </QueryState>
            {candidates.isSuccess && (
              <ManagementPagination
                page={page}
                pageSize={20}
                totalItems={candidates.data.meta.total_items}
                onPageChange={(next) => {
                  setPage(next)
                  setSelected(new Set())
                }}
              />
            )}
            <p className="mt-4 text-xs text-muted-foreground">
              Profiles outside your current scope, inactive accounts and users
              without a current Volunteer role are excluded, including from
              saved counts.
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
              ? `Remove ${confirmation.ids?.length ?? 0} selected volunteer(s) from this shortlist? Their volunteer profiles will remain unchanged.`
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
    </ManagementPage>
  )
}
