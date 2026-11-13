"use client"
import { useState } from "react"
import { useRouter } from "next/navigation"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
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
import { StatusBadge } from "@/components/ui/status-badge"
import { listProfiles } from "../api/directory-api"

export function PublicCoordinatorDirectoryPage() {
  return (
    <PermissionGate permissions="coordinators.assignments.read">
      <Directory />
    </PermissionGate>
  )
}
function Directory() {
  const router = useRouter(),
    access = usePermissions()
  const [search, setSearch] = useState(""),
    [visibility, setVisibility] = useState(""),
    [review, setReview] = useState(""),
    [kind, setKind] = useState(""),
    [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim())
  const params = new URLSearchParams({ page: String(page), page_size: "20" })
  if (term) params.set("search", term)
  if (visibility) params.set("visibility", visibility)
  if (review) params.set("review_status", review)
  if (kind) params.set("kind", kind)
  const query = useQuery({
    queryKey: ["public-coordinators", "list", params.toString()],
    queryFn: ({ signal }) => listProfiles(params, signal),
  })
  function clear() {
    setSearch("")
    setVisibility("")
    setReview("")
    setKind("")
    setPage(1)
  }
  const statuses = [
    "DRAFT",
    "PENDING",
    "APPROVED",
    "CHANGES_REQUESTED",
    "REJECTED",
  ]
  return (
    <ManagementPage
      title="Public Coordinator Directory"
      description="Review public profiles and control which eligible coordinators appear on the website."
    >
      <FilterBar
        activeCount={[search, visibility, review, kind].filter(Boolean).length}
        onClear={clear}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
      >
        <SearchField
          label="Search coordinators"
          value={search}
          onChange={(value) => {
            setSearch(value)
            setPage(1)
          }}
        />
        <Choice
          label="Visibility"
          value={visibility}
          onChange={(value) => {
            setVisibility(value)
            setPage(1)
          }}
          options={[
            { value: "", label: "All visibility" },
            { value: "PUBLISHED", label: "Published" },
            { value: "NOT_PUBLISHED", label: "Not published" },
          ]}
        />
        <Choice
          label="Review status"
          value={review}
          onChange={(value) => {
            setReview(value)
            setPage(1)
          }}
          options={[
            { value: "", label: "All review statuses" },
            ...statuses.map((value) => ({
              value,
              label: value.replaceAll("_", " ").toLowerCase(),
            })),
          ]}
        />
        <Choice
          label="Appointment"
          value={kind}
          onChange={(value) => {
            setKind(value)
            setPage(1)
          }}
          options={[
            { value: "", label: "All appointments" },
            { value: "ORGANIZATION", label: "Organization / Institution" },
            { value: "ADMINISTRATIVE_AREA", label: "Dzongkhag" },
          ]}
        />
      </FilterBar>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
        emptyMessage="No eligible coordinators match these filters."
      >
        <RecordsTable
          headers={[
            "Coordinator",
            "Current assignments",
            "Visibility",
            "Review status",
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
              <TableCell>{row.name}</TableCell>
              <TableCell>
                {row.assignments.map((a, i) => (
                  <p key={i}>
                    {a.role}:{" "}
                    {[a.organization, a.dzongkhag].filter(Boolean).join(" · ")}
                  </p>
                ))}
              </TableCell>
              <TableCell>
                <StatusBadge>
                  {row.visibility === "PUBLISHED"
                    ? "Published"
                    : "Not published"}
                </StatusBadge>
              </TableCell>
              <TableCell>
                <StatusBadge>
                  {row.review_status.replaceAll("_", " ").toLowerCase()}
                </StatusBadge>
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={row.name}
                  actions={[
                    {
                      label: "Preview",
                      run: () =>
                        router.push(
                          `/dashboard/public-coordinators/${row.id}?preview=1`
                        ),
                    },
                    ...(access.can("coordinators.assignments.manage")
                      ? [
                          {
                            label: "Edit public profile",
                            run: () =>
                              router.push(
                                `/dashboard/public-coordinators/${row.id}`
                              ),
                          },
                          {
                            label:
                              row.review_status === "PENDING"
                                ? "Review and publish"
                                : row.visibility === "PUBLISHED"
                                  ? "Unpublish"
                                  : "Prepare for publication",
                            run: () =>
                              router.push(
                                `/dashboard/public-coordinators/${row.id}`
                              ),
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
    </ManagementPage>
  )
}
