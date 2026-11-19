"use client"
import { useEffect, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { Plus, ClipboardList } from "lucide-react"
import { Button } from "@/components/ui/button"
import { StatusBadge } from "@/components/ui/status-badge"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  ManagementPage,
  FilterBar,
  SearchField,
  Choice,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  ManagementPagination,
  ActionMenu,
} from "@/features/management/components/workflow-ui"
import { listShortlists } from "../api/shortlists-api"
import { formatDate } from "@/features/management/lib/workflow"
export const shortlistPermissions = [
  "volunteers.read_all",
  "volunteers.read_scoped",
] as const
export const baseRoute = "/dashboard/volunteer-shortlisting"

export function VolunteerShortlistingPage() {
  return (
    <PermissionGate permissions={shortlistPermissions} mode="any">
      <Shortlists />
    </PermissionGate>
  )
}
function Shortlists() {
  const router = useRouter()
  const [search, setSearch] = useState(""),
    [status, setStatus] = useState("ACTIVE"),
    [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim())
  const params = new URLSearchParams({
    search: term,
    status,
    page: String(page),
    page_size: "20",
  })
  const query = useQuery({
    queryKey: ["management", "volunteer-shortlists", "list", params.toString()],
    queryFn: ({ signal }) => listShortlists(params, signal),
  })
  useEffect(() => {
    if (query.isSuccess && page > Math.max(1, query.data.meta.total_pages)) {
      setPage(Math.max(1, query.data.meta.total_pages))
    }
  }, [query.isSuccess, query.data?.meta.total_pages, page])
  function clear() {
    setSearch("")
    setStatus("ACTIVE")
    setPage(1)
  }
  return (
    <ManagementPage
      title="Volunteer Shortlisting"
      description="Create and manage your saved volunteer shortlists. Only volunteers within your permitted scope are shown."
    >
      <FilterBar
        activeCount={
          [search.trim(), status !== "ACTIVE"].filter(Boolean).length
        }
        onClear={clear}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        action={
          <Button
            nativeButton={false}
            render={<Link href={`${baseRoute}/new`} />}
          >
            <Plus />
            Create shortlist
          </Button>
        }
      >
        <SearchField
          label="Search shortlists"
          value={search}
          onChange={(v) => {
            setSearch(v)
            setPage(1)
          }}
        />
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
            : "Create a shortlist, then choose volunteers to add to it."
        }
      >
        <RecordsTable
          headers={[
            "Shortlist",
            "Purpose",
            "Volunteers",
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
                <Button
                  variant="link"
                  onClick={() => router.push(`${baseRoute}/${row.id}`)}
                >
                  {row.name}
                </Button>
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
                      run: () => router.push(`${baseRoute}/${row.id}`),
                    },
                    ...(row.status === "ACTIVE"
                      ? [
                          {
                            label: "Edit details",
                            run: () =>
                              router.push(`${baseRoute}/${row.id}/edit`),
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
      <p className="mt-4 text-xs text-muted-foreground">
        Shortlists are private to your account. Shortlisting does not register,
        approve or notify volunteers.
      </p>
    </ManagementPage>
  )
}
