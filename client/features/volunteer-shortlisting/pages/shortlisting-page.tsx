"use client"
import {
  BulkSelectAll,
  BulkSelectRow,
  CatalogBulkActions,
  CatalogBulkProvider,
  type BulkAction,
} from "@/features/catalog-management/components/catalog-bulk-actions"
import { useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { Plus, ClipboardList } from "lucide-react"
import { Button } from "@/components/ui/button"
import { StatusBadge } from "@/components/ui/status-badge"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import { useManagementMutation as useMutation } from "@/features/management/hooks/use-management-mutation"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  FilterBar,
  SearchField,
  Choice,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  ManagementPagination,
  ActionMenu,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import {
  deleteShortlist,
  listShortlists,
  setShortlistStatus,
} from "../api/shortlists-api"
import type { Shortlist } from "../types"
import { formatDate } from "@/features/management/lib/workflow"
import { shortlistWorkspace, type ShortlistKind } from "../lib/routes"

export function VolunteerShortlists({
  kind = "volunteer",
}: {
  kind?: ShortlistKind
}) {
  const { detailBase: shortlistDetailBase, people } = shortlistWorkspace(kind)
  const router = useRouter()
  const cache = useQueryClient()
  const [search, setSearch] = useState(""),
    [status, setStatus] = useState("ACTIVE"),
    [page, setPage] = useState(1)
  const [deleting, setDeleting] = useState<Shortlist | null>(null)
  const deletion = useMutation(
    async (row: Shortlist) => deleteShortlist(row.id, row.version, kind),
    [["management", "volunteer-shortlists"]]
  )
  const term = useDebouncedValue(search.trim())
  const params = new URLSearchParams({
    search: term,
    status,
    page: String(page),
    page_size: "20",
  })
  const query = useQuery({
    queryKey: [
      "management",
      "volunteer-shortlists",
      kind,
      "list",
      params.toString(),
    ],
    queryFn: ({ signal }) => listShortlists(params, signal, kind),
  })
  if (query.isSuccess && page > Math.max(1, query.data.meta.total_pages)) {
    setPage(Math.max(1, query.data.meta.total_pages))
  }
  function clear() {
    setSearch("")
    setStatus("ACTIVE")
    setPage(1)
  }
  const shortlistRows = query.data?.data ?? []
  const byId = new Map(shortlistRows.map((row) => [row.id, row]))
  async function changeSelectedStatus(
    id: string,
    action: "archive" | "restore"
  ) {
    const row = byId.get(id)
    if (!row) throw new Error("This shortlist is no longer on the page.")
    await setShortlistStatus(id, row.version, action, kind)
  }
  const operations: BulkAction[] = [
    {
      id: "archive",
      label: "Archive",
      completed: "archived",
      description:
        "Archived shortlists become read-only and can be restored later.",
      eligible: (id) => byId.get(id)?.status === "ACTIVE",
      run: (id) => changeSelectedStatus(id, "archive"),
    },
    {
      id: "restore",
      label: "Restore",
      completed: "restored",
      description: "Restored shortlists become active and editable again.",
      eligible: (id) => byId.get(id)?.status === "ARCHIVED",
      run: (id) => changeSelectedStatus(id, "restore"),
    },
  ]
  const content = (
    <>
      <FilterBar
        secondaryActions={<CatalogBulkActions />}
        activeCount={
          [search.trim(), status !== "ACTIVE"].filter(Boolean).length
        }
        onClear={clear}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        action={
          <Button
            nativeButton={false}
            render={<Link href={`${shortlistDetailBase}/new`} />}
          >
            <Plus />
            Create shortlist
          </Button>
        }
        primaryControl={
          <SearchField
            label="Search shortlists"
            value={search}
            onChange={(v) => {
              setSearch(v)
              setPage(1)
            }}
          />
        }
      >
        <Choice
          label="Status"
          value={status}
          onChange={(v) => {
            setStatus(v)
            setPage(1)
          }}
          options={[
            { value: "ACTIVE", label: "Active" },
            { value: "ARCHIVED", label: "Archived" },
          ]}
        />
      </FilterBar>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
        emptyIcon={ClipboardList}
        emptyTitle={
          search
            ? "No matching shortlists"
            : status === "ARCHIVED"
              ? "No archived shortlists"
              : "No shortlists yet"
        }
        emptyMessage={
          search
            ? "Try another name or clear your filters."
            : `Create a shortlist, then choose ${people} to add to it.`
        }
      >
        <RecordsTable
          selection={<BulkSelectAll />}
          headers={[
            "Shortlist",
            "Purpose",
            kind === "coordinator" ? "Coordinators" : "Volunteers",
            "Updated",
            "Status",
            "Actions",
          ]}
          footer={
            <ManagementPagination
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
                <BulkSelectRow id={row.id} name={row.name}>
                  <Button
                    variant="link"
                    nativeButton={false}
                    render={<Link href={`${shortlistDetailBase}/${row.id}`} />}
                  >
                    {row.name}
                  </Button>
                </BulkSelectRow>
              </TableCell>
              <TableCell>
                <p className="line-clamp-2 max-w-sm whitespace-pre-line text-muted-foreground">
                  {row.purpose || "—"}
                </p>
              </TableCell>
              <TableCell>{row.volunteer_count}</TableCell>
              <TableCell>{formatDate(row.updated_at)}</TableCell>
              <TableCell>
                <StatusBadge>
                  {row.status === "ACTIVE" ? "Active" : "Archived"}
                </StatusBadge>
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={row.name}
                  actions={[
                    {
                      label: "Open shortlist",
                      run: () =>
                        router.push(`${shortlistDetailBase}/${row.id}`),
                    },
                    ...(row.status === "ACTIVE"
                      ? [
                          {
                            label: "Edit details",
                            run: () =>
                              router.push(
                                `${shortlistDetailBase}/${row.id}/edit`
                              ),
                          },
                        ]
                      : []),
                    {
                      label: "Delete shortlist",
                      destructive: true,
                      run: () => setDeleting(row),
                    },
                  ]}
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
      {deleting && (
        <ReviewConfirmation
          title="Delete shortlist"
          description={`Permanently delete “${deleting.name}” and its saved selections? This cannot be undone.`}
          confirmLabel="Delete shortlist"
          withComment={false}
          destructive
          pending={deletion.isPending}
          onCancel={() => setDeleting(null)}
          onConfirm={() => deletion.mutateAsync(deleting)}
        />
      )}
    </>
  )
  return (
    <CatalogBulkProvider
      records={shortlistRows}
      scope={JSON.stringify([kind, search, status, page])}
      operations={operations}
      disabled={deletion.isPending || Boolean(deleting)}
      onComplete={() =>
        cache.invalidateQueries({
          queryKey: ["management", "volunteer-shortlists"],
        })
      }
    >
      {content}
    </CatalogBulkProvider>
  )
}
