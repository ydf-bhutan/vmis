"use client"
import { ListToolbar } from "@/components/list-toolbar"
import {
  CatalogStatusFilter,
  type CatalogStatus,
} from "@/features/catalog-management/components/catalog-status-filter"

import { nextSortDirection, type SortDirection } from "@/lib/table-sort"
import { useId, useRef, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { GraduationCap, Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { confirmLeave } from "@/lib/leave-guard"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Switch } from "@/components/ui/switch"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  useQualifications,
  useQualification,
  useSaveQualification,
  useQualificationStatus,
} from "../hooks/use-qualifications"
import type { Qualification } from "../api/qualifications-api"
import {
  ManagementPage,
  SearchField,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
} from "@/features/management/components/workflow-ui"
import { StatusBadge } from "@/features/locations/components/management-controls"
import { CatalogEditorSection as RecordPage } from "@/features/catalog-management/components/catalog-editor-section"
import { managementError } from "@/features/management/lib/workflow"

import {
  CATALOG_NAME_MAX_LENGTH,
  CATALOG_DESCRIPTION_MAX_LENGTH,
} from "@/features/catalog-management/lib/catalog-limits"
import { CatalogCharacterCount } from "@/features/catalog-management/components/catalog-character-count"

import { CatalogRowActions } from "@/features/catalog-management/components/catalog-row-actions"

import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"

import { useQueryClient } from "@tanstack/react-query"
import {
  deleteQualification,
  setQualificationActive,
} from "../api/qualifications-api"

function QualificationForm({
  record,
  onClose,
}: {
  record?: Qualification
  onClose: () => void
}) {
  const id = useId(),
    mutation = useSaveQualification(),
    lock = useRef(false)
  const [name, setName] = useState(record?.name ?? ""),
    [description, setDescription] = useState(record?.description ?? ""),
    [error, setError] = useState("")
  const changes = useFormChanges({ name, description }, (values) => {
    setName(values.name)
    setDescription(values.description)
    setError("")
  })
  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (lock.current || mutation.isPending) return
    if (
      !name.trim() ||
      name.trim().length > CATALOG_NAME_MAX_LENGTH ||
      description.trim().length > CATALOG_DESCRIPTION_MAX_LENGTH
    ) {
      setError(
        "Enter a name up to 255 characters and a description up to 10,000 characters."
      )
      return
    }
    lock.current = true
    setError("")
    try {
      await mutation.mutateAsync({
        id: record?.id,
        input: { name: name.trim(), description: description.trim() || null },
      })
      onClose()
    } catch (problem) {
      setError(managementError(problem))
    } finally {
      lock.current = false
    }
  }
  return (
    <RecordPage
      icon={GraduationCap}
      title={record ? "Edit Qualification" : "Add Qualification"}
      description="Manage choices available during registration."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form
        noValidate
        onSubmit={(event) => void submit(event)}
        className="space-y-5"
      >
        <fieldset disabled={mutation.isPending} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor={`${id}-name`}>
              Qualification Name{" "}
              <span className="text-destructive" aria-hidden="true">
                *
              </span>
            </Label>
            <Input
              id={`${id}-name`}
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={CATALOG_NAME_MAX_LENGTH}
              required
              className="bg-card"
              aria-invalid={Boolean(error && !name.trim())}
            />
            <CatalogCharacterCount
              value={name}
              maxLength={CATALOG_NAME_MAX_LENGTH}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${id}-description`}>
              Qualification Description{" "}
              <span className="text-muted-foreground">(optional)</span>
            </Label>
            <Textarea
              id={`${id}-description`}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
              rows={6}
              className="resize-y bg-card"
              placeholder="Describe this qualification (optional)"
            />
            <CatalogCharacterCount
              value={description}
              maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
              plainText
            />
          </div>
        </fieldset>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <FormActions
          changes={changes}
          editing={Boolean(record)}
          pending={mutation.isPending}
          saved={mutation.isSuccess}
        >
          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="outline"
              disabled={mutation.isPending}
              onClick={() => confirmLeave(onClose)}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Saving..." : "Add Qualification"}
            </Button>
          </div>
        </FormActions>
      </form>
    </RecordPage>
  )
}

function Content() {
  const queryClient = useQueryClient()
  const access = usePermissions()
  const [search, setSearch] = useState(""),
    [status, setStatus] = useState("all"),
    [page, setPage] = useState(1)
  const [sortOrder, setSortOrder] = useState<SortDirection>("asc")
  const term = useDebouncedValue(search.trim())
  const query = useQualifications({
    page,
    page_size: 20,
    search: term || undefined,
    sort_order: sortOrder,
    is_active: status === "all" ? undefined : status === "active",
  })
  const mutation = useQualificationStatus()
  const hasFilters = Boolean(search.trim() || status !== "all" || page > 1)
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
  return (
    <CatalogBulkProvider
      records={query.data?.data ?? []}
      scope={JSON.stringify([page, search, status, sortOrder])}
      disabled={query.isFetching || search.trim() !== term}
      onDelete={
        access.can("qualifications.delete") ? deleteQualification : undefined
      }
      onDeactivate={
        access.can("qualifications.deactivate")
          ? (id) => setQualificationActive({ id, active: false })
          : undefined
      }
      onReactivate={
        access.can("qualifications.deactivate")
          ? (id) => setQualificationActive({ id, active: true })
          : undefined
      }
      onComplete={async () => {
        await Promise.all(
          [["qualifications"], ["registration", "directory"], ["users"]].map(
            (queryKey) => queryClient.invalidateQueries({ queryKey })
          )
        )
      }}
    >
      <ManagementPage
        title="Qualifications"
        description="Manage highest qualification choices available to volunteers and coordinator applicants."
      >
        <ListToolbar
          onRefresh={() => void query.refetch()}
          refreshing={query.isFetching}
          className="mb-4"
          secondaryActions={<CatalogBulkActions />}
          actions={
            !showEmptyCreate &&
            access.can("qualifications.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/qualifications/new" />}
              >
                <Plus /> Add Qualification
              </Button>
            )
          }
          primaryControl={
            <SearchField
              label="Search qualifications"
              value={search}
              onChange={(value) => {
                setSearch(value)
                setPage(1)
              }}
            />
          }
        >
          <CatalogStatusFilter
            value={status as CatalogStatus}
            onChange={(value) => {
              setStatus(value)
              setPage(1)
            }}
          />
        </ListToolbar>
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
          empty={!query.data?.data.length}
          emptyTitle={
            hasFilters ? "No matching records" : "No qualifications yet"
          }
          emptyIcon={GraduationCap}
          emptyMessage={
            hasFilters
              ? "Try a different search or clear your filters."
              : "Qualifications will appear here once they have been added."
          }
          emptyAction={
            hasFilters ? (
              <Button
                variant="outline"
                onClick={() => {
                  setSearch("")
                  setStatus("all")
                  setPage(1)
                }}
              >
                Clear filters
              </Button>
            ) : access.can("qualifications.create") ? (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/qualifications/new" />}
              >
                <Plus />
                Add Qualification
              </Button>
            ) : undefined
          }
        >
          <RecordsTable
            selection={
              (access.can("qualifications.delete") ||
                access.can("qualifications.deactivate")) && <BulkSelectAll />
            }
            headers={["Qualification", "Description", "Status", "Actions"]}
            sort={{
              column: 0,
              direction: sortOrder,
              onToggle: () => {
                setSortOrder(nextSortDirection(sortOrder))
                setPage(1)
              },
            }}
            footer={
              <DataTablePagination
                page={page}
                pageSize={20}
                totalItems={query.data?.meta.total_items ?? 0}
                onPageChange={setPage}
              />
            }
          >
            {query.data?.data.map((record) => (
              <TableRow key={record.id}>
                <TableCell>
                  <BulkSelectRow id={record.id} name={record.name}>
                    {record.name}
                  </BulkSelectRow>
                </TableCell>
                <TableCell className="max-w-sm whitespace-normal">
                  {record.description ?? "—"}
                </TableCell>
                <TableCell>
                  <div className="flex items-center gap-2">
                    <Switch
                      checked={record.is_active}
                      disabled={
                        !access.can("qualifications.deactivate") ||
                        mutation.isPending
                      }
                      aria-label={`${record.is_active ? "Deactivate" : "Activate"} ${record.name}`}
                      onCheckedChange={(active) =>
                        mutation.mutate({ id: record.id, active })
                      }
                    />
                    <StatusBadge active={record.is_active} />
                  </div>
                </TableCell>
                <TableCell>
                  <CatalogRowActions
                    name={record.name}
                    singular="Qualification"
                    editHref={`/dashboard/qualifications/${record.id}/edit`}
                    canEdit={access.can("qualifications.update")}
                    canDelete={access.can("qualifications.delete")}
                    onDelete={async () => {
                      await deleteQualification(record.id)
                      await Promise.all(
                        [
                          ["qualifications"],
                          ["registration", "directory"],
                          ["users"],
                        ].map((queryKey) =>
                          queryClient.invalidateQueries({ queryKey })
                        )
                      )
                    }}
                  />
                </TableCell>
              </TableRow>
            ))}
          </RecordsTable>
        </QueryState>
      </ManagementPage>
    </CatalogBulkProvider>
  )
}
export function QualificationsPage() {
  return (
    <PermissionGate permissions="qualifications.read">
      <Content />
    </PermissionGate>
  )
}

function QualificationEditor({ recordId }: { recordId?: string }) {
  const router = useRouter()
  const query = useQualification(recordId ?? "")
  if (recordId && query.isPending)
    return (
      <main className="mx-auto w-full max-w-[900px] space-y-5 p-5 sm:p-7">
        <p role="status">Loading qualification…</p>
      </main>
    )
  if (recordId && query.isError)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <RecordPage
          title="Qualification unavailable"
          description={query.error.message}
          onClose={() => router.push("/dashboard/qualifications")}
          pending={false}
        >
          <Button onClick={() => void query.refetch()}>Retry</Button>
        </RecordPage>
      </main>
    )
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <QualificationForm
        key={recordId ?? "new"}
        record={recordId ? query.data : undefined}
        onClose={() => router.push("/dashboard/qualifications")}
      />
    </main>
  )
}

export function QualificationFormPage({ recordId }: { recordId?: string }) {
  return (
    <PermissionGate
      permissions={
        recordId
          ? ["qualifications.read", "qualifications.update"]
          : "qualifications.create"
      }
    >
      <QualificationEditor key={recordId ?? "new"} recordId={recordId} />
    </PermissionGate>
  )
}
