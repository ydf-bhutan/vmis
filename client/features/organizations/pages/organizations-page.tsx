"use client"
import { BannerPattern } from "@/components/banner-pattern"
import {
  BulkSelectAll,
  BulkSelectRow,
  CatalogBulkActions,
  CatalogBulkProvider,
  type BulkAction,
} from "@/features/catalog-management/components/catalog-bulk-actions"
import { changeOrganizationStatus } from "../api/organizations-api"
import { useQueryClient } from "@tanstack/react-query"
import { OrganizationProfileDetails } from "@/features/organizations/components/organization-profile-details"
import { OrganizationAddress } from "@/features/organizations/components/organization-address"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"

import { ArrowLeft, Building2, ChevronDown, Pencil } from "lucide-react"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useEffect, useRef, useState } from "react"
import { usePathname, useRouter } from "next/navigation"
import Link from "next/link"
import { Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { PageTitle } from "@/components/page-title"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import type { LocationSummary } from "@/features/locations/types"
import {
  organizationKeys,
  useOrganizations,
  useOrganization,
  useOrganizationStatus,
  useDeleteOrganization,
} from "../hooks/use-organizations"
import type { Organization } from "../types/organization"
import { OrganizationForm } from "../components/organization-form"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { OrganizationAssignments } from "@/features/coordinators/pages/coordinators-page"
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
  WorkflowStatus,
  ActionMenu,
  DetailFields,
  RelatedPerson,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import {
  OrganizationTypeChoice,
  TypeName,
  LocationFilter,
} from "@/features/management/components/management-selectors"
import {
  StatusCards,
  useStatusCounts,
} from "@/features/management/components/status-cards"
import { formatDate } from "@/features/management/lib/workflow"

const statusOptions = [
  { value: "all", label: "Status" },
  { value: "ACTIVE", label: "Active" },
  { value: "SUSPENDED", label: "Suspended" },
  { value: "ARCHIVED", label: "Archived" },
]

export function OrganizationsPage() {
  return (
    <PermissionGate
      permissions={["organizations.read", "organizations.read_scoped"]}
      mode="any"
    >
      <OrganizationList />
    </PermissionGate>
  )
}
function OrganizationList() {
  const cache = useQueryClient()
  const access = usePermissions(),
    [search, setSearch] = useState(""),
    [status, setStatus] = useState(""),
    [type, setType] = useState(""),
    [location, setLocation] = useState<LocationSummary | null>(null),
    [page, setPage] = useState(1),
    [selected, setSelected] = useRecordRoute("/dashboard/organizations")
  const pathname = usePathname(),
    router = useRouter()
  const creating = pathname.endsWith("/new"),
    editing = creating || pathname.endsWith("/edit")
  const editQuery = useOrganization(
    editing &&
      !creating &&
      access.can(["organizations.update", "organizations.update_scoped"], "any")
      ? selected
      : ""
  )
  function setEditing(row: Organization | "new" | null) {
    router.push(
      row === "new"
        ? "/dashboard/organizations/new"
        : row
          ? `/dashboard/organizations/${encodeURIComponent(row.id)}/edit`
          : "/dashboard/organizations"
    )
  }
  const term = useDebouncedValue(search.trim()),
    query = useOrganizations({
      search: term,
      status,
      organization_type_id: type,
      location_id: location?.id,
      page,
      page_size: 20,
    }),
    // Coordinators only see active ones, so the cards would repeat the total.
    showCounts = access.can("organizations.read"),
    counts = useStatusCounts(
      organizationKeys.all,
      "/api/v1/admin/organizations/summary",
      { enabled: showCounts && !selected && !editing }
    )
  function changeStatus(next: string) {
    setStatus(next)
    setPage(1)
  }
  function clear() {
    setSearch("")
    setStatus("")
    setType("")
    setLocation(null)
    setPage(1)
  }
  if (selected && !editing)
    return (
      <main className="mx-auto w-full max-w-[1150px] min-w-0 p-5 sm:p-7 lg:p-8">
        <OrganizationDetails
          id={selected}
          onClose={() => setSelected("")}
          onEdit={(row) => {
            setEditing(row)
          }}
        />
      </main>
    )
  if (editing)
    return (
      <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
        <PermissionGate
          permissions={
            creating
              ? ["organizations.create"]
              : ["organizations.update", "organizations.update_scoped"]
          }
          mode="any"
        >
          {creating ? (
            <OrganizationForm onClose={() => setEditing(null)} />
          ) : (
            <RecordEditorLoader
              query={editQuery}
              onClose={() => setEditing(null)}
            />
          )}
        </PermissionGate>
      </main>
    )
  const hasFilters = Boolean(
    [search.trim(), status, type, location?.id].filter(Boolean).length ||
    page > 1
  )
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
  const bulkRecords = query.data?.data ?? []
  const mayActivate = new Set(
    bulkRecords
      .filter((row) => row.status !== "ACTIVE" && row.status !== "ARCHIVED")
      .map((row) => row.id)
  )
  const maySuspend = new Set(
    bulkRecords
      .filter((row) => row.status !== "SUSPENDED" && row.status !== "ARCHIVED")
      .map((row) => row.id)
  )
  const operations: BulkAction[] = []
  if (access.can("organizations.activate"))
    operations.push({
      id: "activate",
      label: "Activate",
      completed: "activated",
      description:
        "These Organizations / Institutions will be available for selection.",
      eligible: (id) => mayActivate.has(id),
      run: (id) => changeOrganizationStatus({ id, action: "activate" }),
    })
  if (access.can("organizations.suspend"))
    operations.push({
      id: "suspend",
      label: "Suspend",
      completed: "suspended",
      destructive: true,
      description:
        "These Organizations / Institutions will become unavailable for new selections.",
      eligible: (id) => maySuspend.has(id),
      run: (id) => changeOrganizationStatus({ id, action: "suspend" }),
    })
  const content = (
    <ManagementPage
      title="Organization / Institution Management"
      description="Manage schools, colleges, youth groups, and other participating organizations / institutions."
    >
      {showCounts && (
        <StatusCards
          label="Organizations / Institutions by status"
          className="mb-6"
          counts={counts}
          statuses={["ACTIVE", "SUSPENDED", "ARCHIVED"]}
          options={statusOptions}
          value={status}
          cleared=""
          onChange={changeStatus}
        />
      )}
      <FilterBar
        secondaryActions={operations.length > 0 && <CatalogBulkActions />}
        action={
          !showEmptyCreate &&
          access.can("organizations.create") && (
            <Button onClick={() => setEditing("new")}>
              <Plus />
              Add Organization / Institution
            </Button>
          )
        }
        activeCount={
          [search.trim(), status, type, location?.id].filter(Boolean).length
        }
        onClear={clear}
        onRefresh={() => {
          void query.refetch()
          if (showCounts) void counts.refetch()
        }}
        refreshing={query.isFetching}
        advanced={
          <>
            <LocationFilter
              value={location}
              onChange={(next) => {
                setLocation(next)
                setPage(1)
              }}
            />
          </>
        }
        primaryControl={
          <SearchField
            label="Search organizations / institutions"
            value={search}
            onChange={(next) => {
              setSearch(next)
              setPage(1)
            }}
          />
        }
      >
        <Choice
          label="Status"
          value={status || "all"}
          onChange={(next) => changeStatus(next === "all" ? "" : next)}
          options={statusOptions}
        />
        <OrganizationTypeChoice
          value={type}
          onChange={(next) => {
            setType(next)
            setPage(1)
          }}
          all
        />
      </FilterBar>
      <QueryState
        emptyIcon={Building2}
        emptyTitle={
          hasFilters
            ? "No matching records"
            : "No organizations / institutions yet"
        }
        emptyMessage={
          hasFilters
            ? "No organizations / institutions match the selected filters."
            : "Organizations / Institutions will appear here once they have been added."
        }
        emptyAction={
          hasFilters ? (
            <Button variant="outline" onClick={clear}>
              Clear Filters
            </Button>
          ) : (
            access.can("organizations.create") && (
              <Button onClick={() => setEditing("new")}>
                <Plus />
                Add Organization / Institution
              </Button>
            )
          )
        }
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
      >
        <RecordsTable
          selection={operations.length > 0 && <BulkSelectAll />}
          headers={[
            "Organization / Institution",
            "Type",
            "Status",
            "Created",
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
                <BulkSelectRow id={row.id} name={row.name}>
                  <div className="flex min-w-0 items-center gap-3">
                    <OrganizationLogo
                      fileId={row.logo_file_id}
                      path={`/api/v1/organizations/${encodeURIComponent(row.id)}/logo-url`}
                      className="size-9"
                      decorative
                    />
                    <Button
                      variant="ghost"
                      className="h-auto min-w-0 p-0 text-left whitespace-normal"
                      onClick={() => setSelected(row.id)}
                    >
                      {row.name}
                    </Button>
                  </div>
                </BulkSelectRow>
              </TableCell>
              <TableCell>
                <TypeName id={row.organization_type_id} />
              </TableCell>
              <TableCell>
                <WorkflowStatus status={row.status} />
              </TableCell>
              <TableCell className="whitespace-nowrap">
                {formatDate(row.created_at)}
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={row.name}
                  actions={[
                    { label: "View Details", run: () => setSelected(row.id) },
                  ]}
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </ManagementPage>
  )
  return (
    <CatalogBulkProvider
      records={bulkRecords}
      scope={JSON.stringify([search, page, status, type, location?.id])}
      operations={operations}
      onComplete={() =>
        Promise.all([
          cache.invalidateQueries({ queryKey: organizationKeys.all }),
          cache.invalidateQueries({
            queryKey: ["registration", "organizations"],
          }),
        ])
      }
    >
      {content}
    </CatalogBulkProvider>
  )
}
export function RecordEditorLoader({
  query,
  onClose,
}: {
  query: ReturnType<typeof useOrganization>
  onClose: () => void
}) {
  if (!query.data)
    return (
      <CatalogEditorSection
        title="Edit Organization / Institution"
        description="Loading organization / institution information."
        onClose={onClose}
        icon={Building2}
      >
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        />
      </CatalogEditorSection>
    )
  return (
    <OrganizationForm
      key={query.data.id}
      organization={query.data}
      onClose={onClose}
    />
  )
}
export function OrganizationDetails({
  id,
  onClose,
  onEdit,
}: {
  id: string
  onClose: () => void
  onEdit: (row: Organization) => void
}) {
  const access = usePermissions(),
    query = useOrganization(id),
    mutation = useOrganizationStatus(),
    deletion = useDeleteOrganization(onClose),
    [action, setAction] = useState<"activate" | "suspend" | "delete" | null>(
      null
    )
  const row = query.data
  const pending = mutation.isPending || deletion.isPending
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (row?.id) heading.current?.focus({ preventScroll: true })
  }, [row?.id])
  const statusActions = row
    ? (["activate", "suspend", "delete"] as const).filter(
        (item) =>
          access.can(`organizations.${item}`) &&
          (item === "delete" || row.status !== "ARCHIVED") &&
          !(item === "activate" && row.status === "ACTIVE") &&
          !(item === "suspend" && row.status === "SUSPENDED")
      )
    : []
  return (
    <section
      className="space-y-6"
      aria-label="Organization / Institution details"
    >
      <Button variant="outline" onClick={onClose} disabled={pending}>
        <ArrowLeft /> Back
      </Button>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {row && (
          <div className="space-y-6">
            <Card className="relative">
              <BannerPattern variant="spaced" />
              <CardContent className="relative flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex min-w-0 items-start gap-4">
                  <OrganizationLogo
                    fileId={row.logo_file_id}
                    path={`/api/v1/organizations/${encodeURIComponent(id)}/logo-url`}
                    decorative
                  />
                  <div className="min-w-0 space-y-2">
                    <PageTitle
                      ref={heading}
                      tabIndex={-1}
                      className="[overflow-wrap:anywhere] outline-none"
                    >
                      {row.name}
                    </PageTitle>
                    <p className="text-sm text-muted-foreground">
                      <TypeName id={row.organization_type_id} />
                    </p>
                    <WorkflowStatus status={row.status} />
                  </div>
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  {access.can(
                    ["volunteers.read_all", "volunteers.read_scoped"],
                    "any"
                  ) && (
                    <Button
                      variant="outline"
                      nativeButton={false}
                      role="link"
                      render={
                        <Link
                          href={`/dashboard/volunteers?organization_id=${encodeURIComponent(row.id)}&organization_name=${encodeURIComponent(row.name)}`}
                        />
                      }
                    >
                      Manage members
                    </Button>
                  )}
                  {access.can(
                    ["organizations.update", "organizations.update_scoped"],
                    "any"
                  ) && (
                    <Button variant="outline" onClick={() => onEdit(row)}>
                      <Pencil /> Edit
                    </Button>
                  )}
                  {statusActions.length === 1 &&
                  statusActions[0] === "activate" ? (
                    <Button
                      variant="outline"
                      disabled={pending}
                      onClick={() => setAction("activate")}
                    >
                      Activate
                    </Button>
                  ) : (
                    statusActions.length > 0 && (
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          render={
                            <Button variant="outline" disabled={pending} />
                          }
                        >
                          Other actions <ChevronDown />
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end" className="min-w-40">
                          {statusActions.map((item) => (
                            <DropdownMenuItem
                              key={item}
                              onClick={() => setAction(item)}
                              className={
                                item !== "activate"
                                  ? "text-destructive"
                                  : undefined
                              }
                            >
                              {item.charAt(0).toUpperCase() + item.slice(1)}
                            </DropdownMenuItem>
                          ))}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    )
                  )}
                </div>
              </CardContent>
            </Card>

            <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(260px,340px)]">
              <div className="min-w-0 space-y-6">
                <Card>
                  <CardContent className="space-y-5">
                    <h2 className="text-base font-semibold">
                      Organization / Institution profile
                    </h2>
                    <OrganizationProfileDetails
                      details={row}
                      certificatePath={`/api/v1/organizations/${encodeURIComponent(id)}/registration-certificate-url`}
                    />
                  </CardContent>
                </Card>
                {access.can("coordinators.assignments.read") && (
                  <OrganizationAssignments organizationId={id} />
                )}
              </div>
              <div className="min-w-0 space-y-6">
                <Card>
                  <CardContent className="space-y-5 [&_dl]:grid-cols-1">
                    <h2 className="text-base font-semibold">
                      Contact and address
                    </h2>
                    <DetailFields
                      surface="plain"
                      fields={[
                        ["Email", row.email],
                        ["Phone", row.phone],
                        [
                          "Address",
                          <OrganizationAddress
                            key="address"
                            countryId={row.country_id}
                            locationId={row.location_id}
                          />,
                        ],
                      ]}
                    />
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="space-y-5 [&_dl]:grid-cols-1">
                    <h2 className="text-base font-semibold">
                      Record information
                    </h2>
                    <DetailFields
                      surface="plain"
                      fields={[
                        ["Approved", formatDate(row.approved_at)],
                        [
                          "Approved by",
                          row.approved_by_user_id ? (
                            <RelatedPerson
                              key="approver"
                              id={row.approved_by_user_id}
                              people={row.people}
                            />
                          ) : (
                            "—"
                          ),
                        ],
                        ["Created", formatDate(row.created_at)],
                        ["Updated", formatDate(row.updated_at)],
                      ]}
                    />
                  </CardContent>
                </Card>
              </div>
            </div>
            {action && (
              <ReviewConfirmation
                withComment={false}
                title={`${action.charAt(0).toUpperCase() + action.slice(1)} Organization / Institution`}
                description={
                  action === "delete"
                    ? `Permanently delete ${row.name}? This cannot be undone. Organizations / Institutions with related records cannot be deleted.`
                    : `${action.charAt(0).toUpperCase() + action.slice(1)} ${row.name}?`
                }
                confirmLabel={action === "delete" ? "Delete" : "Confirm"}
                destructive={action !== "activate"}
                pending={pending}
                onConfirm={async () => {
                  if (action === "delete") {
                    await deletion.mutateAsync(id)
                  } else {
                    await mutation.mutateAsync({ id, action })
                  }
                }}
                onCancel={() => setAction(null)}
              />
            )}
          </div>
        )}
      </QueryState>
    </section>
  )
}
