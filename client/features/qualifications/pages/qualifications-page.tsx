"use client"
import { useId, useRef, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { EllipsisVertical, Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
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
  Choice,
  QueryState,
  RecordPage,
  RecordsTable,
  TableRow,
  TableCell,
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
  const term = useDebouncedValue(search.trim())
  const query = useQualifications({
    page,
    page_size: 20,
    search: term || undefined,
    is_active: status === "all" ? undefined : status === "active",
  })
  const mutation = useQualificationStatus()
  return (
    <ManagementPage
      title="Qualifications"
      description="Manage highest qualification choices available to volunteers and coordinator applicants."
      action={
        access.can("qualifications.create") && (
          <Button
            nativeButton={false}
            render={<Link href="/dashboard/qualifications/new" />}
          >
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
                {access.can("qualifications.update") ? (
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    nativeButton={false}
                    render={
                      <Link
                        href={`/dashboard/qualifications/${record.id}/edit`}
                      />
                    }
                    aria-label={`Edit ${record.name}`}
                  >
                    <EllipsisVertical className="size-4" />
                  </Button>
                ) : (
                  <span className="text-muted-foreground">—</span>
                )}
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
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
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7">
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
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7">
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
