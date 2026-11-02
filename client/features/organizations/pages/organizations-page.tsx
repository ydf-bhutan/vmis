"use client"
import { OrganizationProfileDetails } from "@/features/organizations/components/organization-profile-details"
import { OrganizationAddress } from "@/features/organizations/components/organization-address"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"

import { Building2 } from "lucide-react"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import { usePathname, useRouter } from "next/navigation"
import { Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import type { LocationSummary } from "@/features/locations/types"
import {
  useOrganizations,
  useOrganization,
  useOrganizationStatus,
} from "../hooks/use-organizations"
import type { Organization } from "../types/organization"
import { OrganizationForm } from "../components/organization-form"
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
  RecordPage,
  DetailFields,
  RelatedPerson,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import {
  OrganizationTypeChoice,
  TypeName,
  LocationFilter,
} from "@/features/management/components/management-selectors"
import { formatDate } from "@/features/management/lib/workflow"
export function OrganizationsPage() {
  return (
    <PermissionGate permissions="organizations.read">
      <OrganizationList />
    </PermissionGate>
  )
}
function OrganizationList() {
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
    editing && !creating && access.can("organizations.update") ? selected : ""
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
    })
  function clear() {
    setSearch("")
    setStatus("")
    setType("")
    setLocation(null)
    setPage(1)
  }
  if (selected && !editing)
    return (
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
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
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        <PermissionGate
          permissions={
            creating ? "organizations.create" : "organizations.update"
          }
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
  return (
    <ManagementPage
      title="Organization / Institution Management"
      description="Manage schools, colleges, youth groups, and other participating organizations / institutions."
    >
      <FilterBar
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
        onRefresh={() => void query.refetch()}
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
      >
        <SearchField
          label="Search organizations / institutions"
          value={search}
          onChange={(next) => {
            setSearch(next)
            setPage(1)
          }}
        />
        <Choice
          label="Status"
          value={status || "all"}
          onChange={(next) => {
            setStatus(next === "all" ? "" : next)
            setPage(1)
          }}
          options={[
            { value: "all", label: "All statuses" },
            ...["ACTIVE", "SUSPENDED", "ARCHIVED"].map((value) => ({
              value,
              label: value.charAt(0) + value.slice(1).toLowerCase(),
            })),
          ]}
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
          headers={[
            "Organization / Institution",
            "Type",
            "Registration No.",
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
                <Button
                  variant="ghost"
                  className="h-auto p-0 text-left whitespace-normal"
                  onClick={() => setSelected(row.id)}
                >
                  {row.name}
                </Button>
              </TableCell>
              <TableCell>
                <TypeName id={row.organization_type_id} />
              </TableCell>
              <TableCell>{row.registration_number ?? "—"}</TableCell>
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
                    ...(access.can("organizations.update")
                      ? [{ label: "Edit", run: () => setEditing(row) }]
                      : []),
                    ...(access.can("coordinators.assignments.read")
                      ? [
                          {
                            label: "View Coordinators",
                            run: () => setSelected(row.id),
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
function RecordEditorLoader({
  query,
  onClose,
}: {
  query: ReturnType<typeof useOrganization>
  onClose: () => void
}) {
  if (!query.data)
    return (
      <RecordPage
        title="Edit Organization / Institution"
        description="Loading organization / institution information."
        onClose={onClose}
      >
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        />
      </RecordPage>
    )
  return (
    <OrganizationForm
      key={query.data.id}
      organization={query.data}
      onClose={onClose}
    />
  )
}
function OrganizationDetails({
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
    [action, setAction] = useState<"activate" | "suspend" | "archive" | null>(
      null
    )
  const row = query.data
  return (
    <RecordPage
      title={row?.name ?? "Organization / Institution Details"}
      description="Organization / Institution information and coordinator assignments."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {row && (
          <div className="space-y-6">
            {row.logo_file_id && (
              <OrganizationLogo
                fileId={row.logo_file_id}
                path={`/api/v1/organizations/${id}/logo-url`}
              />
            )}
            <OrganizationProfileDetails
              details={row}
              certificatePath={`/api/v1/organizations/${id}/registration-certificate-url`}
            />
            <DetailFields
              fields={[
                ["Name", row.name],
                ["Type", <TypeName key="type" id={row.organization_type_id} />],
                ["Registration number", row.registration_number],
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
                ["Status", <WorkflowStatus key="status" status={row.status} />],
                ["Approved", formatDate(row.approved_at)],
                [
                  "Approved by",
                  row.approved_by_user_id ? (
                    <RelatedPerson
                      key="approver"
                      id={row.approved_by_user_id}
                    />
                  ) : (
                    "—"
                  ),
                ],
                ["Created", formatDate(row.created_at)],
                ["Updated", formatDate(row.updated_at)],
              ]}
            />
            <div className="flex flex-wrap gap-2">
              {access.can("organizations.update") && (
                <Button variant="outline" onClick={() => onEdit(row)}>
                  Edit
                </Button>
              )}
              {row.status !== "ARCHIVED" &&
                (["activate", "suspend", "archive"] as const)
                  .filter(
                    (item) =>
                      access.can(`organizations.${item}`) &&
                      !(item === "activate" && row.status === "ACTIVE") &&
                      !(item === "suspend" && row.status === "SUSPENDED")
                  )
                  .map((item) => (
                    <Button
                      key={item}
                      variant={item === "archive" ? "destructive" : "outline"}
                      disabled={mutation.isPending}
                      onClick={() => setAction(item)}
                    >
                      {item.charAt(0).toUpperCase() + item.slice(1)}
                    </Button>
                  ))}
            </div>
            {access.can("coordinators.assignments.read") && (
              <OrganizationAssignments organizationId={id} />
            )}
            {action && (
              <ReviewConfirmation
                withComment={false}
                title={`${action.charAt(0).toUpperCase() + action.slice(1)} Organization / Institution`}
                description={
                  action === "archive"
                    ? `Archive ${row.name}? This preserves historical records and cannot be reversed through this action.`
                    : `${action.charAt(0).toUpperCase() + action.slice(1)} ${row.name}?`
                }
                confirmLabel="Confirm"
                destructive={action !== "activate"}
                pending={mutation.isPending}
                onConfirm={() => mutation.mutateAsync({ id, action })}
                onCancel={() => setAction(null)}
              />
            )}
          </div>
        )}
      </QueryState>
    </RecordPage>
  )
}
