"use client"
import {
  BulkSelectionCell,
  BulkSelectionHead,
  CatalogBulkActions,
  CatalogBulkProvider,
  type BulkAction,
} from "@/features/catalog-management/components/catalog-bulk-actions"

import { SearchField } from "@/components/search-field"
import { useEffect, useRef, useState } from "react"
import Link from "next/link"
import Image from "next/image"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  EllipsisVertical,
  FileText,
  LayoutGrid,
  LibraryBig,
  List,
  Play,
  Plus,
  RotateCcw,
  SlidersHorizontal,
} from "lucide-react"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { SortableTableHead } from "@/components/ui/table-sort"
import { nextSortDirection, type SortDirection } from "@/lib/table-sort"
import { PageTitle } from "@/components/page-title"
import { Badge } from "@/components/ui/badge"
import { Checkbox } from "@/components/ui/checkbox"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Label } from "@/components/ui/label"
import {
  Popover,
  PopoverContent,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  deleteResource,
  resourceAction,
  setResourceActive,
} from "../api/resources-api"
import { ResourceStatusBadge } from "../components/resource-status-badge"
import { DeleteResourceDialog } from "../components/delete-resource-dialog"
import { ResourceCategoryFilter } from "../components/resource-category-filter"
import { publicResourceKeys } from "../hooks/use-public-resources"
import {
  resourceKeys,
  useInfiniteManagedResources,
  useManagedResources,
} from "../hooks/use-resources"
import type { ResourceFilters, ResourceSummary } from "../types/resource"

type ResourceView = "table" | "cards"

function ResourceActions({
  record,
  canUpdate,
  canDelete,
  onDelete,
}: {
  record: ResourceSummary
  canUpdate: boolean
  canDelete: boolean
  onDelete: (record: ResourceSummary) => void
}) {
  if (!canUpdate && !canDelete) return null
  if (!canDelete)
    return (
      <Button
        variant="outline"
        size="sm"
        nativeButton={false}
        render={<Link href={`/dashboard/resources/${record.id}/edit`} />}
      >
        Edit
      </Button>
    )
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="outline"
            size="sm"
            aria-label={`Actions for ${record.name}`}
          />
        }
      >
        <EllipsisVertical aria-hidden="true" /> Actions
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        {canUpdate && (
          <DropdownMenuItem
            render={<Link href={`/dashboard/resources/${record.id}/edit`} />}
          >
            Edit
          </DropdownMenuItem>
        )}
        <DropdownMenuItem
          variant="destructive"
          onClick={() => onDelete(record)}
        >
          Delete
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "long",
    year: "numeric",
    timeZone: value.length === 10 ? "UTC" : undefined,
  }).format(new Date(value))
}

function ResourceMaterials({ record }: { record: ResourceSummary }) {
  if (
    !record.attachment_count &&
    !record.youtube_video_id &&
    !record.learning_platform_url
  ) {
    return <span className="text-muted-foreground">No materials attached</span>
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      {record.attachment_count > 0 && (
        <Badge variant="outline" className="gap-1.5">
          <FileText aria-hidden="true" />
          {record.attachment_count} document
          {record.attachment_count === 1 ? "" : "s"}
        </Badge>
      )}
      {record.youtube_video_id && (
        <Badge variant="outline" className="gap-1.5">
          <Play aria-hidden="true" /> Video
        </Badge>
      )}
      {record.learning_platform_url && (
        <Badge variant="outline">Learning platform</Badge>
      )}
    </div>
  )
}

function ResourceCover({ record }: { record: ResourceSummary }) {
  if (record.youtube_video_id) {
    return (
      <Link
        href={`/dashboard/resources/${record.id}`}
        aria-label={`Watch ${record.name}`}
        className="group/resource-cover relative block aspect-video overflow-hidden bg-muted focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-ring"
      >
        <Image
          src={`https://i.ytimg.com/vi/${record.youtube_video_id}/hqdefault.jpg`}
          alt={`Video thumbnail for ${record.name}`}
          fill
          sizes="(min-width: 768px) 33vw, 100vw"
          unoptimized
          className="object-cover transition-transform duration-300 group-hover/resource-cover:scale-[1.03]"
        />
        <span className="absolute inset-0 flex items-center justify-center bg-black/15 transition-colors group-hover/resource-cover:bg-black/30">
          <span className="flex size-12 items-center justify-center rounded-full bg-background/95 text-foreground shadow-sm">
            <Play className="ml-0.5 size-5 fill-current" aria-hidden="true" />
          </span>
        </span>
      </Link>
    )
  }

  return (
    <div className="flex aspect-video items-center justify-center gap-3 bg-muted/60 text-muted-foreground">
      <FileText className="size-8" aria-hidden="true" />
      <span className="text-sm font-medium">
        {record.learning_platform_url
          ? "Learning platform"
          : record.attachment_count > 0
            ? `${record.attachment_count} ${record.attachment_count === 1 ? "document" : "documents"}`
            : "Learning resource"}
      </span>
    </div>
  )
}

export function ResourcesManagementPage() {
  const access = usePermissions()
  const manager = access.can("resources.read")
  const canUpdate = access.can("resources.update")
  const canCreate = access.can("resources.create")
  const canDelete = access.can("resources.delete")
  const queryClient = useQueryClient()
  const [search, setSearch] = useState("")
  const [categoryName, setCategoryName] = useState("")
  const [view, setView] = useState<ResourceView>("cards")
  const [deleting, setDeleting] = useState<ResourceSummary | null>(null)
  const [changingStatus, setChangingStatus] = useState<{
    id: string
    active: boolean
  } | null>(null)
  const debounced = useDebouncedSearch(search.trim())
  const [filters, setFilters] = useState<Omit<ResourceFilters, "search">>({
    page: 1,
    status: "ALL",
    category_id: "ALL",
    material_type: "ALL",
    sort_by: "created_at",
    sort_order: "desc",
  })
  const listFilters = { ...filters, search: debounced }
  function sortResources(
    sortBy: ResourceFilters["sort_by"],
    firstDirection: SortDirection
  ) {
    setFilters((current) => ({
      ...current,
      page: 1,
      sort_by: sortBy,
      sort_order:
        current.sort_by === sortBy
          ? nextSortDirection(current.sort_order)
          : firstDirection,
    }))
  }
  const tableQuery = useManagedResources(listFilters, view === "table")
  const cardsQuery = useInfiniteManagedResources(listFilters, view === "cards")
  const lastTablePage = Math.max(1, tableQuery.data?.meta.total_pages ?? 1)
  if (
    view === "table" &&
    tableQuery.isSuccess &&
    !tableQuery.isPlaceholderData &&
    filters.page > lastTablePage
  )
    setFilters((current) => ({ ...current, page: lastTablePage }))
  const records =
    view === "cards"
      ? (cardsQuery.data?.pages.flatMap((page) => page.data) ?? [])
      : (tableQuery.data?.data ?? [])
  const activeQuery = view === "cards" ? cardsQuery : tableQuery
  const setFilter = <K extends keyof typeof filters>(
    key: K,
    value: (typeof filters)[K]
  ) =>
    setFilters((current) => ({
      ...current,
      [key]: value,
      page: key === "page" ? (value as number) : 1,
    }))

  const setMaterialChecked = (
    material: "DOCUMENTS" | "VIDEOS",
    checked: boolean
  ) => {
    setFilters((current) => {
      const documents =
        material === "DOCUMENTS"
          ? checked
          : current.material_type === "DOCUMENTS" ||
            current.material_type === "ANY"
      const videos =
        material === "VIDEOS"
          ? checked
          : current.material_type === "VIDEOS" ||
            current.material_type === "ANY"
      return {
        ...current,
        page: 1,
        material_type:
          documents && videos
            ? "ANY"
            : documents
              ? "DOCUMENTS"
              : videos
                ? "VIDEOS"
                : "ALL",
      }
    })
  }

  const statusMutation = useMutation({
    mutationFn: ({
      record,
      active,
    }: {
      record: ResourceSummary
      active: boolean
    }) => setResourceActive(record.id, active),
    onMutate: ({ record, active }) =>
      setChangingStatus({ id: record.id, active }),
    onSuccess: async (resource) => {
      toast.success(
        resource.status === "ACTIVE"
          ? "Resource activated."
          : "Resource made inactive."
      )
      await queryClient.invalidateQueries({ queryKey: resourceKeys.all })
      await queryClient.invalidateQueries({ queryKey: publicResourceKeys.all })
      setChangingStatus(null)
    },
    onError: (error) => {
      setChangingStatus(null)
      toast.error(error.message)
    },
  })

  const hasFilterCriteria = Boolean(
    search.trim() ||
    filters.status !== "ALL" ||
    filters.category_id !== "ALL" ||
    (filters.material_type ?? "ALL") !== "ALL" ||
    filters.sort_by !== "created_at" ||
    filters.sort_order !== "desc"
  )
  const hasFilters = hasFilterCriteria || filters.page > 1
  const clearFilters = () => {
    setSearch("")
    setCategoryName("")
    setFilters((current) => ({
      ...current,
      page: 1,
      status: "ALL",
      category_id: "ALL",
      material_type: "ALL",
      sort_by: "created_at",
      sort_order: "desc",
    }))
  }
  const showEmptyCreate =
    activeQuery.isSuccess && !records.length && !hasFilters
  const emptyState = (
    <ListEmptyState
      icon={LibraryBig}
      title="No resources yet"
      description="Documents, guides, and learning materials will appear here once they are available."
      filtered={hasFilters}
      onReset={clearFilters}
      createAction={
        canCreate && (
          <Button
            nativeButton={false}
            render={<Link href="/dashboard/resources/new" />}
          >
            <Plus />
            New Resource
          </Button>
        )
      }
    />
  )
  const loadingState = (
    <div className="space-y-4 rounded-lg border bg-card p-5" role="status">
      {Array.from({ length: 5 }, (_, index) => (
        <Skeleton key={index} className="h-7 w-full" />
      ))}
    </div>
  )
  const errorState = (
    <div role="alert" className="rounded-lg border bg-card p-5">
      <p>{activeQuery.error?.message ?? "Resources could not be loaded."}</p>
      <Button
        variant="outline"
        className="mt-3"
        onClick={() => void activeQuery.refetch()}
      >
        Retry
      </Button>
    </div>
  )
  const listState =
    !records.length && activeQuery.isError
      ? errorState
      : !records.length && activeQuery.isPending
        ? loadingState
        : !records.length && activeQuery.isSuccess
          ? emptyState
          : null

  const loadMoreRef = useRef<HTMLDivElement>(null)
  const { hasNextPage, isFetching, isFetchNextPageError, fetchNextPage } =
    cardsQuery
  useEffect(() => {
    if (view !== "cards") return
    const sentinel = loadMoreRef.current
    if (!sentinel || !hasNextPage || isFetching || isFetchNextPageError) {
      return
    }
    if (!("IntersectionObserver" in window)) {
      void fetchNextPage()
      return
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) void fetchNextPage()
      },
      { rootMargin: "360px 0px" }
    )
    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [view, hasNextPage, isFetching, isFetchNextPageError, fetchNextPage])

  const renderPagination = () => {
    if (!tableQuery.data) return null
    return (
      <DataTablePagination
        page={filters.page}
        pageSize={tableQuery.data.meta.page_size}
        totalItems={tableQuery.data.meta.total_items}
        onPageChange={(page) => setFilter("page", page)}
      />
    )
  }

  const renderCards = () => {
    if (!cardsQuery.data) return null
    return (
      <>
        <div className="grid min-w-0 grid-cols-[repeat(auto-fill,minmax(min(100%,22rem),1fr))] items-stretch gap-5">
          {records.map((record) => (
            <Card key={record.id} className="min-w-0 gap-0 py-0">
              <ResourceCover record={record} />
              <CardHeader className="gap-2 px-5 pt-5">
                <div className="flex min-w-0 items-start justify-between gap-3">
                  <CardTitle className="min-w-0 text-base">
                    <Link
                      className="line-clamp-2 rounded-sm hover:text-primary-text focus-visible:underline focus-visible:outline-none"
                      href={`/dashboard/resources/${record.id}`}
                    >
                      {record.name}
                    </Link>
                  </CardTitle>
                  <Badge
                    variant="outline"
                    className="max-w-[45%] shrink-0 truncate"
                  >
                    {record.category.name}
                  </Badge>
                </div>
                <p className="text-sm text-muted-foreground">
                  Added {formatDate(record.created_at)}
                </p>
              </CardHeader>
              <CardContent className="flex min-w-0 flex-col gap-4 px-5 pt-4 pb-5">
                <div>
                  <ResourceMaterials record={record} />
                </div>

                {manager && (
                  <div>
                    <p className="mb-1 text-xs font-medium text-muted-foreground">
                      Available to
                    </p>
                    <p className="truncate text-sm" title={record.access_label}>
                      {record.access_label}
                    </p>
                  </div>
                )}

                {manager && (
                  <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
                    <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-2">
                      {record.status !== "ARCHIVED" && (
                        <div className="flex items-center gap-2">
                          <Switch
                            checked={
                              changingStatus?.id === record.id
                                ? changingStatus.active
                                : record.status === "ACTIVE"
                            }
                            disabled={!canUpdate || statusMutation.isPending}
                            onCheckedChange={(active) =>
                              statusMutation.mutate({ record, active })
                            }
                            aria-label={`${record.status === "ACTIVE" ? "Make inactive" : "Activate"} ${record.name}`}
                          />
                        </div>
                      )}
                      <ResourceStatusBadge
                        status={record.status}
                        draftLabel="Inactive"
                      />
                    </div>
                    <ResourceActions
                      record={record}
                      canUpdate={canUpdate}
                      canDelete={canDelete}
                      onDelete={setDeleting}
                    />
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
        {cardsQuery.isFetchNextPageError ? (
          <div className="flex flex-col items-center gap-2 py-8 text-center">
            <p className="text-sm text-muted-foreground">
              More resources could not be loaded.
            </p>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void cardsQuery.fetchNextPage()}
            >
              Try again
            </Button>
          </div>
        ) : cardsQuery.isFetchingNextPage ? (
          <div className="flex justify-center py-8" role="status">
            <span className="text-sm text-muted-foreground">
              Loading more resources…
            </span>
          </div>
        ) : cardsQuery.hasNextPage ? (
          <div
            ref={loadMoreRef}
            className="h-10"
            role="status"
            aria-label="More resources load as you scroll"
          />
        ) : null}
      </>
    )
  }

  const renderTable = () => {
    if (!tableQuery.data) return null
    const page = tableQuery.data
    return (
      <TableFrame>
        <Table
          responsive
          className={
            manager ? "min-w-[1120px] text-sm" : "min-w-[760px] text-sm"
          }
        >
          <TableHeader>
            <TableRow>
              <BulkSelectionHead />
              <SortableTableHead
                className="min-w-56 pl-4"
                label="Resource"
                direction={
                  filters.sort_by === "name" ? filters.sort_order : undefined
                }
                onSort={() => sortResources("name", "asc")}
              />
              <TableHead className="min-w-40">Category</TableHead>
              <SortableTableHead
                className="min-w-40"
                label="Date added"
                direction={
                  filters.sort_by === "created_at"
                    ? filters.sort_order
                    : undefined
                }
                initialDirection="desc"
                onSort={() => sortResources("created_at", "desc")}
              />
              <SortableTableHead
                className="min-w-36"
                label="Resource date"
                direction={
                  filters.sort_by === "resource_date"
                    ? filters.sort_order
                    : undefined
                }
                initialDirection="desc"
                onSort={() => sortResources("resource_date", "desc")}
              />
              <TableHead className="min-w-44">Available materials</TableHead>
              {manager && (
                <>
                  <TableHead className="min-w-40">Access</TableHead>
                  <TableHead className="min-w-44">Status</TableHead>
                  <TableHead className="w-14 text-center">
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </>
              )}
            </TableRow>
          </TableHeader>
          <TableBody>
            {page.data.map((record) => (
              <TableRow key={record.id}>
                <BulkSelectionCell id={record.id} name={record.name} />
                <TableCell
                  mobile="title"
                  className="max-w-80 truncate pl-4 font-medium"
                  title={record.name}
                >
                  <Link
                    className="hover:text-primary-text focus-visible:underline"
                    href={`/dashboard/resources/${record.id}`}
                  >
                    {record.name}
                  </Link>
                </TableCell>
                <TableCell
                  mobileLabel="Category"
                  className="max-w-56 truncate"
                  title={record.category.name}
                >
                  {record.category.name}
                </TableCell>
                <TableCell
                  mobileLabel="Date added"
                  className="whitespace-nowrap"
                >
                  {formatDate(record.created_at)}
                </TableCell>
                <TableCell
                  mobileLabel="Resource date"
                  className="whitespace-nowrap"
                >
                  {formatDate(record.resource_date)}
                </TableCell>
                <TableCell mobile="wide" mobileLabel="Available materials">
                  <ResourceMaterials record={record} />
                </TableCell>
                {manager && (
                  <>
                    <TableCell
                      mobileLabel="Access"
                      className="max-w-56 truncate"
                      title={record.access_label}
                    >
                      {record.access_label}
                    </TableCell>
                    <TableCell mobile="status">
                      <div className="flex items-center gap-2">
                        {record.status !== "ARCHIVED" && (
                          <Switch
                            checked={
                              changingStatus?.id === record.id
                                ? changingStatus.active
                                : record.status === "ACTIVE"
                            }
                            disabled={!canUpdate || statusMutation.isPending}
                            onCheckedChange={(active) =>
                              statusMutation.mutate({ record, active })
                            }
                            aria-label={`${record.status === "ACTIVE" ? "Make inactive" : "Activate"} ${record.name}`}
                          />
                        )}
                        <ResourceStatusBadge
                          status={record.status}
                          draftLabel="Inactive"
                        />
                      </div>
                    </TableCell>
                    <TableCell mobile="action" className="text-center">
                      {canUpdate || canDelete ? (
                        <ResourceActions
                          record={record}
                          canUpdate={canUpdate}
                          canDelete={canDelete}
                          onDelete={setDeleting}
                        />
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </TableCell>
                  </>
                )}
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {renderPagination()}
      </TableFrame>
    )
  }

  const tableBulk = manager && view === "table"
  const bulkRecords = tableQuery.data?.data ?? []
  const archived = new Set(
    bulkRecords.filter((row) => row.status === "ARCHIVED").map((row) => row.id)
  )
  const operations: BulkAction[] = []
  if (tableBulk && access.can("resources.archive"))
    operations.push(
      {
        id: "archive",
        label: "Archive",
        completed: "archived",
        description:
          "Archived resources leave the library and can be restored later.",
        eligible: (id) => !archived.has(id),
        run: (id) => resourceAction(id, "archive"),
      },
      {
        id: "restore",
        label: "Restore",
        completed: "restored",
        description:
          "Each archived resource returns to its previous status and keeps its access settings.",
        eligible: (id) => archived.has(id),
        run: (id) => resourceAction(id, "restore"),
      }
    )
  if (tableBulk && canDelete)
    operations.push({
      id: "delete",
      label: "Delete",
      completed: "deleted",
      destructive: true,
      description: "These resources will be removed from the library.",
      run: deleteResource,
    })
  const content = (
    <main className="w-full min-w-0 p-5 sm:p-7 lg:p-8">
      <PageTitle icon={LibraryBig}>Resources Library</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        {manager
          ? "Manage documents, guides, and learning materials for volunteers and coordinators."
          : "Browse documents, guides, and learning materials available to you."}
      </p>

      <Tabs
        value={view}
        onValueChange={(value) => {
          if (value === "table" || value === "cards") setView(value)
        }}
        className="mt-7 w-full min-w-0 gap-0"
      >
        <ListToolbar
          onRefresh={() => void activeQuery.refetch()}
          refreshing={activeQuery.isFetching}
          className="mb-4"
          secondaryActions={
            <>
              {tableBulk && <CatalogBulkActions />}
              <TabsList aria-label="Resource view">
                <TabsTrigger value="cards" aria-label="Card view">
                  <LayoutGrid />
                  <span className="hidden sm:inline">Cards</span>
                </TabsTrigger>
                <TabsTrigger value="table" aria-label="Table view">
                  <List />
                  <span className="hidden sm:inline">Table</span>
                </TabsTrigger>
              </TabsList>
            </>
          }
          actions={
            !showEmptyCreate &&
            canCreate && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/resources/new" />}
              >
                <Plus className="size-4" /> New Resource
              </Button>
            )
          }
          primaryControl={
            <SearchField
              label="Search resources"
              value={search}
              onChange={(next) => {
                setSearch(next)
                setFilter("page", 1)
              }}
            />
          }
        >
          <Popover>
            <PopoverTrigger
              render={<Button variant="outline" className="bg-card" />}
            >
              <SlidersHorizontal aria-hidden="true" />
              Filters
              {(filters.category_id !== "ALL" ||
                (filters.material_type ?? "ALL") !== "ALL" ||
                (manager && filters.status !== "ALL")) && (
                <Badge variant="secondary">
                  {Number(filters.category_id !== "ALL") +
                    Number((filters.material_type ?? "ALL") !== "ALL") +
                    Number(manager && filters.status !== "ALL")}
                </Badge>
              )}
            </PopoverTrigger>
            <PopoverContent
              align="start"
              className="w-80 max-w-[calc(100vw-2rem)] gap-4 p-4"
            >
              <PopoverTitle>Filter resources</PopoverTitle>
              {manager && (
                <div className="space-y-2">
                  <Label htmlFor="resource-status-filter">Status</Label>
                  <Select
                    value={filters.status}
                    onValueChange={(value) =>
                      setFilter(
                        "status",
                        (value ?? "ALL") as ResourceFilters["status"]
                      )
                    }
                  >
                    <SelectTrigger
                      id="resource-status-filter"
                      aria-label="Filter resources by status"
                      className="w-full bg-card"
                    >
                      <SelectValue>
                        {filters.status === "ALL"
                          ? "Status"
                          : filters.status === "DRAFT"
                            ? "Inactive"
                            : filters.status.charAt(0) +
                              filters.status.slice(1).toLowerCase()}
                      </SelectValue>
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="ALL">Status</SelectItem>
                      <SelectItem value="DRAFT">Inactive</SelectItem>
                      <SelectItem value="ACTIVE">Active</SelectItem>
                      <SelectItem value="ARCHIVED">Archived</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              )}
              <div className="space-y-2">
                <Label htmlFor="resource-category-filter">Category</Label>
                <ResourceCategoryFilter
                  value={filters.category_id}
                  selectedName={categoryName}
                  onChange={(value, name) => {
                    setCategoryName(name)
                    setFilter("category_id", value)
                  }}
                />
              </div>
              <fieldset className="space-y-3">
                <legend className="text-sm font-medium">Materials</legend>
                <Label className="flex cursor-pointer items-center gap-2">
                  <Checkbox
                    checked={
                      filters.material_type === "DOCUMENTS" ||
                      filters.material_type === "ANY"
                    }
                    onCheckedChange={(checked) =>
                      setMaterialChecked("DOCUMENTS", checked)
                    }
                  />{" "}
                  Documents
                </Label>
                <Label className="flex cursor-pointer items-center gap-2">
                  <Checkbox
                    checked={
                      filters.material_type === "VIDEOS" ||
                      filters.material_type === "ANY"
                    }
                    onCheckedChange={(checked) =>
                      setMaterialChecked("VIDEOS", checked)
                    }
                  />{" "}
                  Videos
                </Label>
                <p className="text-xs text-muted-foreground">
                  Match any selected material. Leave both unchecked to show all
                  resources.
                </p>
              </fieldset>
              {hasFilterCriteria && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={clearFilters}
                >
                  <RotateCcw aria-hidden="true" /> Clear filters
                </Button>
              )}
            </PopoverContent>
          </Popover>
          {view === "cards" && (
            <Select
              value={`${filters.sort_by}:${filters.sort_order}`}
              onValueChange={(value) => {
                const [sortBy, sortOrder] = (value ?? "created_at:desc").split(
                  ":"
                )
                setFilters((current) => ({
                  ...current,
                  sort_by: sortBy as ResourceFilters["sort_by"],
                  sort_order: sortOrder as ResourceFilters["sort_order"],
                  page: 1,
                }))
              }}
            >
              <SelectTrigger
                aria-label="Sort resources"
                className="w-full bg-card sm:w-40"
              >
                <SelectValue>
                  {filters.sort_by === "name"
                    ? `Name ${filters.sort_order === "asc" ? "A–Z" : "Z–A"}`
                    : filters.sort_by === "resource_date"
                      ? `Resource date ${filters.sort_order === "asc" ? "oldest" : "newest"}`
                      : filters.sort_order === "asc"
                        ? "Oldest added"
                        : "Newest added"}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="created_at:desc">Newest added</SelectItem>
                <SelectItem value="created_at:asc">Oldest added</SelectItem>
                <SelectItem value="name:asc">Name A–Z</SelectItem>
                <SelectItem value="name:desc">Name Z–A</SelectItem>
                <SelectItem value="resource_date:desc">
                  Resource date, newest
                </SelectItem>
                <SelectItem value="resource_date:asc">
                  Resource date, oldest
                </SelectItem>
              </SelectContent>
            </Select>
          )}
        </ListToolbar>

        <TabsContent value="table">{listState ?? renderTable()}</TabsContent>
        <TabsContent value="cards">{listState ?? renderCards()}</TabsContent>
      </Tabs>
      <DeleteResourceDialog
        resource={deleting}
        onClose={() => setDeleting(null)}
        onDeleted={() => setFilters((current) => ({ ...current, page: 1 }))}
      />
    </main>
  )
  return (
    <CatalogBulkProvider
      records={bulkRecords}
      scope={JSON.stringify([view, filters, search])}
      operations={operations}
      disabled={
        tableQuery.isFetching ||
        search.trim() !== debounced ||
        statusMutation.isPending ||
        Boolean(deleting)
      }
      onComplete={() =>
        Promise.all([
          queryClient.invalidateQueries({ queryKey: resourceKeys.all }),
          queryClient.invalidateQueries({ queryKey: publicResourceKeys.all }),
        ])
      }
    >
      {content}
    </CatalogBulkProvider>
  )
}
