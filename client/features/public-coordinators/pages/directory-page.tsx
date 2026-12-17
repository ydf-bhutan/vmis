"use client"
import { useState } from "react"
import { useRouter } from "next/navigation"
import { UsersRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  useManagementMutation,
  useManagementQuery as useQuery,
} from "@/features/management/hooks/use-management-mutation"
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
  Person,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  coordinatorAvatarPath,
  listProfiles,
  profileAction,
} from "../api/directory-api"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { publicCoordinatorProfileBase } from "../lib/routes"
import type { ProfileSummary } from "../types"
import { reviewLabels } from "../lib/review-labels"
import { AddProfileDialog } from "../components/add-profile-dialog"

export function PublicCoordinatorDirectory() {
  const router = useRouter(),
    access = usePermissions()
  const [search, setSearch] = useState(""),
    [visibility, setVisibility] = useState(""),
    [review, setReview] = useState(""),
    [kind, setKind] = useState(""),
    [page, setPage] = useState(1)
  const [toUnpublish, setToUnpublish] = useState<ProfileSummary | null>(null)
  const unpublish = useManagementMutation(
    (row: ProfileSummary) => profileAction(row.id, row.version, "hide"),
    [["public-coordinators"], ["public-coordinator-directory"]]
  )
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
  const activeCount = [term, visibility, review, kind].filter(Boolean).length
  const canManage = access.can("coordinators.assignments.manage")
  return (
    <>
      <FilterBar
        activeCount={activeCount}
        onClear={clear}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        action={canManage ? <AddProfileDialog /> : undefined}
        primaryControl={
          <SearchField
            label="Search coordinators"
            value={search}
            onChange={(value) => {
              setSearch(value)
              setPage(1)
            }}
          />
        }
      >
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
            ...Object.entries(reviewLabels).map(([value, label]) => ({
              value,
              label,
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
        emptyIcon={UsersRound}
        emptyTitle={
          activeCount ? "No matching coordinators" : "No eligible coordinators"
        }
        emptyMessage={
          activeCount
            ? "Try a different search or clear your filters."
            : "Coordinators appear here once they have a current appointment that has completed clearance."
        }
        emptyAction={
          activeCount ? (
            <Button variant="outline" onClick={clear}>
              Clear filters
            </Button>
          ) : undefined
        }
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
              <TableCell>
                <Person
                  name={row.name}
                  avatar={
                    <ReviewAvatar
                      name={row.name}
                      fileId={row.avatar_file_id}
                      path={coordinatorAvatarPath(row.id)}
                    />
                  }
                />
              </TableCell>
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
                <StatusBadge>{reviewLabels[row.review_status]}</StatusBadge>
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={row.name}
                  actions={[
                    {
                      label: "Preview",
                      run: () =>
                        router.push(
                          `${publicCoordinatorProfileBase}/${row.id}?preview=1`
                        ),
                    },
                    ...(canManage
                      ? [
                          {
                            // Version 0 means no card has been saved yet.
                            label:
                              row.version === 0
                                ? "Add public profile"
                                : "Edit public profile",
                            run: () =>
                              router.push(
                                `${publicCoordinatorProfileBase}/${row.id}`
                              ),
                          },
                          ...(row.review_status === "PENDING"
                            ? [
                                {
                                  label: "Review and publish",
                                  run: () =>
                                    router.push(
                                      `${publicCoordinatorProfileBase}/${row.id}?preview=1#publication-actions`
                                    ),
                                },
                              ]
                            : []),
                          ...(row.visibility === "PUBLISHED"
                            ? [
                                {
                                  label: "Unpublish",
                                  destructive: true,
                                  run: () => setToUnpublish(row),
                                },
                              ]
                            : []),
                        ]
                      : []),
                  ]}
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
      {toUnpublish && (
        <ReviewConfirmation
          title={`Unpublish ${toUnpublish.name}’s profile?`}
          description="The profile will be removed from the public directory and any pending review will be withdrawn."
          confirmLabel="Unpublish"
          withComment={false}
          destructive
          pending={unpublish.isPending}
          onConfirm={() => unpublish.mutateAsync(toUnpublish)}
          onCancel={() => setToUnpublish(null)}
        />
      )}
    </>
  )
}
