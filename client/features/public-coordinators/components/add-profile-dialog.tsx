"use client"
import { useState } from "react"
import { useRouter } from "next/navigation"
import { ChevronRight, Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { SearchField } from "@/components/search-field"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import { managementError } from "@/features/management/lib/workflow"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { ManagementPagination } from "@/features/management/components/management-layout"
import { coordinatorAvatarPath, listProfiles } from "../api/directory-api"
import { publicCoordinatorProfileBase } from "../lib/routes"

const PAGE_SIZE = 6

/** Pick an eligible coordinator whose card is not public yet, then open its editor. */
export function AddProfileDialog() {
  const router = useRouter()
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState("")
  const [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim())
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(PAGE_SIZE),
    visibility: "NOT_PUBLISHED",
  })
  if (term) params.set("search", term)
  const query = useQuery({
    queryKey: ["public-coordinators", "list", "add", params.toString()],
    queryFn: ({ signal }) => listProfiles(params, signal),
    enabled: open,
  })
  const rows = query.data?.data ?? []
  const total = query.data?.meta.total_items ?? 0
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        if (!next) {
          setSearch("")
          setPage(1)
        }
      }}
    >
      <DialogTrigger render={<Button />}>
        <Plus aria-hidden="true" /> Add profile
      </DialogTrigger>
      <DialogContent className="gap-4 sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Add a public profile</DialogTitle>
          <DialogDescription>
            Choose a coordinator to prepare and publish their card. Only
            coordinators with a current appointment and no public card are
            listed.
          </DialogDescription>
        </DialogHeader>
        <div className="[&>div]:max-w-none">
          <SearchField
            label="Search coordinators"
            value={search}
            onChange={(value) => {
              setSearch(value)
              setPage(1)
            }}
            autoFocus
          />
        </div>
        <div
          className="overflow-hidden rounded-lg border border-border"
          aria-live="polite"
          aria-busy={query.isFetching}
        >
          {query.isPending ? (
            <p className="py-10 text-center text-sm text-muted-foreground">
              Loading coordinators…
            </p>
          ) : query.isError ? (
            <div role="alert" className="space-y-3 p-4 text-sm">
              <p>{managementError(query.error)}</p>
              <Button variant="outline" onClick={() => void query.refetch()}>
                Retry
              </Button>
            </div>
          ) : !rows.length ? (
            <p className="px-4 py-10 text-center text-sm text-muted-foreground">
              {term
                ? "No coordinators match your search."
                : "Every eligible coordinator already has a public card."}
            </p>
          ) : (
            <>
              <ul
                aria-label="Coordinators without a public card"
                className="max-h-[min(24rem,55vh)] divide-y divide-border overflow-y-auto"
              >
                {rows.map((row) => (
                  <li key={row.id}>
                    <Button
                      variant="ghost"
                      className="h-auto w-full justify-start gap-3 rounded-none px-4 py-3 text-left"
                      onClick={() =>
                        router.push(`${publicCoordinatorProfileBase}/${row.id}`)
                      }
                    >
                      <ReviewAvatar
                        name={row.name}
                        fileId={row.avatar_file_id}
                        path={coordinatorAvatarPath(row.id)}
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-medium">
                          {row.name}
                        </span>
                        <span className="block truncate text-xs font-normal text-muted-foreground">
                          {row.assignments
                            .map((a) =>
                              [a.role, a.organization ?? a.dzongkhag]
                                .filter(Boolean)
                                .join(" · ")
                            )
                            .join(", ")}
                        </span>
                      </span>
                      <ChevronRight
                        aria-hidden="true"
                        className="text-muted-foreground"
                      />
                    </Button>
                  </li>
                ))}
              </ul>
              {total > PAGE_SIZE && (
                <ManagementPagination
                  page={page}
                  pageSize={PAGE_SIZE}
                  totalItems={total}
                  onPageChange={setPage}
                />
              )}
            </>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}
