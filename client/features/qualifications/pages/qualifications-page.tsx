"use client"
import { useId, useRef, useState } from "react"
import { Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  useQualifications,
  useSaveQualification,
  useQualificationStatus,
} from "../hooks/use-qualifications"
import type { Qualification } from "../api/qualifications-api"
import {
  ManagementPage,
  SearchField,
  Choice,
  QueryState,
  RecordPage,
  RecordsTable,
  TableRow,
  TableCell,
  ActionMenu,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import { StatusBadge } from "@/features/locations/components/management-controls"
import { managementError } from "@/features/management/lib/workflow"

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
  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (lock.current || mutation.isPending) return
    if (
      !name.trim() ||
      name.trim().length > 255 ||
      description.trim().length > 2000
    ) {
      setError(
        "Enter a name up to 255 characters and a description up to 2,000 characters."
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
      title={record ? "Edit Qualification" : "Add Qualification"}
      description="Manage choices available during registration."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form onSubmit={(event) => void submit(event)} className="space-y-5">
        <fieldset disabled={mutation.isPending} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor={`${id}-name`}>Name *</Label>
            <Input
              id={`${id}-name`}
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={255}
              required
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${id}-description`}>Description</Label>
            <Textarea
              id={`${id}-description`}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              maxLength={2000}
            />
          </div>
        </fieldset>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <Button type="submit" disabled={mutation.isPending}>
          {mutation.isPending ? "Saving…" : "Save Qualification"}
        </Button>
      </form>
    </RecordPage>
  )
}

function Content() {
  const access = usePermissions()
  const [search, setSearch] = useState(""),
    [status, setStatus] = useState("all"),
    [page, setPage] = useState(1)
  const [editing, setEditing] = useState<Qualification | "new" | null>(null),
    [changing, setChanging] = useState<Qualification | null>(null)
  const term = useDebouncedValue(search.trim())
  const query = useQualifications({
    page,
    page_size: 20,
    search: term || undefined,
    is_active: status === "all" ? undefined : status === "active",
  })
  const mutation = useQualificationStatus()
  if (editing)
    return (
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        <QualificationForm
          key={editing === "new" ? "new" : editing.id}
          record={editing === "new" ? undefined : editing}
          onClose={() => setEditing(null)}
        />
      </main>
    )
  return (
    <ManagementPage
      title="Qualifications"
      description="Manage highest qualification choices available to volunteers and coordinator applicants."
      action={
        access.can("qualifications.create") && (
          <Button onClick={() => setEditing("new")}>
            <Plus /> Add Qualification
          </Button>
        )
      }
    >
      <div className="mb-5 grid gap-3 sm:grid-cols-2">
        <SearchField
          label="Search qualifications"
          value={search}
          onChange={(value) => {
            setSearch(value)
            setPage(1)
          }}
        />
        <Choice
          label="Status"
          value={status}
          onChange={(value) => {
            setStatus(value)
            setPage(1)
          }}
          options={[
            { label: "All statuses", value: "all" },
            { label: "Active", value: "active" },
            { label: "Inactive", value: "inactive" },
          ]}
        />
      </div>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
        emptyMessage="No qualifications found."
      >
        <RecordsTable
          headers={["Qualification", "Description", "Status", "Actions"]}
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
              <TableCell>{record.name}</TableCell>
              <TableCell className="max-w-sm whitespace-normal">
                {record.description ?? "—"}
              </TableCell>
              <TableCell>
                <StatusBadge active={record.is_active} />
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={record.name}
                  actions={[
                    ...(access.can("qualifications.update")
                      ? [{ label: "Edit", run: () => setEditing(record) }]
                      : []),
                    ...(access.can("qualifications.deactivate")
                      ? [
                          {
                            label: record.is_active ? "Deactivate" : "Activate",
                            run: () => setChanging(record),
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
      {changing && (
        <ReviewConfirmation
          title={`${changing.is_active ? "Deactivate" : "Activate"} Qualification`}
          description={
            changing.is_active
              ? "Remove this choice from new registrations. Existing profiles keep their qualification."
              : "Make this choice available in registration."
          }
          confirmLabel={changing.is_active ? "Deactivate" : "Activate"}
          pending={mutation.isPending}
          withComment={false}
          onCancel={() => setChanging(null)}
          onConfirm={async () => {
            await mutation.mutateAsync({
              id: changing.id,
              active: !changing.is_active,
            })
          }}
        />
      )}
    </ManagementPage>
  )
}
export function QualificationsPage() {
  return (
    <PermissionGate permissions="qualifications.read">
      <Content />
    </PermissionGate>
  )
}
