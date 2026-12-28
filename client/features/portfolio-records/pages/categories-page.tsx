"use client"
import { StatusBadge } from "@/components/ui/status-badge"
import Link from "next/link"
import { useState, type FormEvent } from "react"
import { useRouter } from "next/navigation"
import { useMutation } from "@tanstack/react-query"
import { Plus, Trophy } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { confirmLeave } from "@/lib/leave-guard"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { PageTitle } from "@/components/page-title"
import { ListToolbar } from "@/components/list-toolbar"
import { ListEmptyState } from "@/components/empty-state"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import {
  BulkSelectAll,
  BulkSelectRow,
  CatalogBulkActions,
  CatalogBulkProvider,
} from "@/features/catalog-management/components/catalog-bulk-actions"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  SearchField,
  ManagementPagination,
} from "@/features/management/components/workflow-ui"
import { ReviewRecordLink } from "@/features/management/components/review-record-link"
import { useManagementQuery } from "@/features/management/hooks/use-management-mutation"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  apiFieldErrors,
  focusFormError,
  zodFieldErrors,
} from "@/lib/api/form-errors"
import { managementError } from "@/features/management/lib/workflow"
import {
  listCategories,
  getCategory,
  saveCategory,
  setAchievementCategoryActive,
  type AchievementCategory,
} from "../api"
import { categorySchema } from "../schemas"
import { useRefreshEvidence } from "../hooks"

const base = "/dashboard/achievement-categories"
export function AchievementCategoriesPage() {
  return (
    <PermissionGate permissions="achievement_categories.manage">
      <Categories />
    </PermissionGate>
  )
}
function Categories() {
  const refresh = useRefreshEvidence()
  const [search, setSearch] = useState(""),
    [page, setPage] = useState(1),
    term = useDebouncedValue(search.trim())
  const query = useManagementQuery({
    queryKey: ["portfolio-records", "category-management", page, term],
    queryFn: ({ signal }) => listCategories(page, term, signal),
  })
  const empty = query.isSuccess && !query.data.data.length,
    filtered = Boolean(search.trim() || page > 1)
  const add = (
    <Button nativeButton={false} render={<Link href={`${base}/new`} />}>
      <Plus /> Add category
    </Button>
  )
  const content = (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 space-y-6 p-5 sm:p-7 lg:p-8">
      <div>
        <PageTitle icon={Trophy}>Achievement categories</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage achievement categories and the number of entries each member
          can submit.
        </p>
      </div>
      <ListToolbar
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        secondaryActions={<CatalogBulkActions />}
        actions={empty && !filtered ? undefined : add}
        primaryControl={
          <SearchField
            label="Search categories"
            value={search}
            onChange={(v) => {
              setSearch(v)
              setPage(1)
            }}
          />
        }
      />
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {empty ? (
          <ListEmptyState
            filtered={filtered}
            onReset={() => {
              setSearch("")
              setPage(1)
            }}
            title="No achievement categories"
            description="Create a category and set its per-user entry limit."
            createAction={add}
          />
        ) : (
          <RecordsTable
            headers={["Category", "Entry limit per user", "Status", "Actions"]}
            selection={<BulkSelectAll />}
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
                  <BulkSelectRow id={row.id} name={row.name}>
                    <Link
                      href={`${base}/${row.id}/edit`}
                      className="font-medium hover:text-primary-text"
                    >
                      {row.name}
                    </Link>
                  </BulkSelectRow>
                  {row.description && (
                    <p className="max-w-xl text-xs text-muted-foreground">
                      {row.description}
                    </p>
                  )}
                </TableCell>
                <TableCell>{row.entry_limit}</TableCell>
                <TableCell>
                  <StatusBadge>
                    {row.is_active ? "Active" : "Inactive"}
                  </StatusBadge>
                </TableCell>
                <TableCell>
                  <ReviewRecordLink
                    href={`${base}/${row.id}/edit`}
                    name={row.name}
                  />
                </TableCell>
              </TableRow>
            ))}
          </RecordsTable>
        )}
      </QueryState>
    </main>
  )
  return (
    <CatalogBulkProvider
      records={query.data?.data ?? []}
      scope={JSON.stringify([search, page])}
      onDeactivate={(id) => setAchievementCategoryActive(id, false)}
      onReactivate={(id) => setAchievementCategoryActive(id, true)}
      onComplete={refresh}
    >
      {content}
    </CatalogBulkProvider>
  )
}
export function AchievementCategoryFormPage({ id }: { id?: string }) {
  const query = useManagementQuery({
    queryKey: ["portfolio-records", "category-management", id],
    queryFn: ({ signal }) => getCategory(id!, signal),
    enabled: Boolean(id),
  })
  return (
    <PermissionGate permissions="achievement_categories.manage">
      <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
        {id ? (
          <QueryState
            loading={query.isPending}
            error={query.error}
            retry={() => void query.refetch()}
          >
            {query.data && (
              <CategoryForm key={query.data.id} row={query.data} />
            )}
          </QueryState>
        ) : (
          <CategoryForm />
        )}
      </main>
    </PermissionGate>
  )
}
function CategoryForm({ row }: { row?: AchievementCategory }) {
  const router = useRouter(),
    refresh = useRefreshEvidence()
  const [form, setForm] = useState({
      name: row?.name ?? "",
      description: row?.description ?? "",
      entry_limit: row?.entry_limit ?? 3,
      is_active: row?.is_active ?? true,
    }),
    [errors, setErrors] = useState<Record<string, string>>({})
  const mutation = useMutation({
    mutationFn: () => saveCategory(categorySchema.parse(form), row?.id),
    onSuccess: async () => {
      await refresh()
      toast.success("Achievement category saved.")
      router.push(base)
    },
    onError: (e) => {
      const mapped = apiFieldErrors(e)
      setErrors(mapped)
      focusFormError(mapped)
    },
  })
  const changes = useFormChanges(form, (values) => {
    setForm(values)
    setErrors({})
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    if (mutation.isPending) return
    const parsed = categorySchema.safeParse(form)
    if (!parsed.success) {
      const mapped = zodFieldErrors(parsed.error)
      setErrors(mapped)
      focusFormError(mapped)
      return
    }
    setErrors({})
    mutation.mutate()
  }
  return (
    <CatalogEditorSection
      title={row ? "Edit achievement category" : "Add achievement category"}
      description="Set a clear category and the maximum number of entries per member."
      icon={Trophy}
      onClose={() => router.push(base)}
      pending={mutation.isPending}
    >
      <form noValidate onSubmit={submit} className="space-y-5">
        <RegistrationField
          name="name"
          label="Category name"
          value={form.name}
          required
          maxLength={100}
          disabled={mutation.isPending}
          error={errors.name}
          onChange={(_, v) => setForm((f) => ({ ...f, name: v }))}
        />
        <RegistrationField
          name="description"
          label="Description"
          value={form.description}
          optional
          type="textarea"
          maxLength={1000}
          disabled={mutation.isPending}
          error={errors.description}
          onChange={(_, v) => setForm((f) => ({ ...f, description: v }))}
        />
        <div className="space-y-2" data-field-name="entry_limit">
          <Label htmlFor="entry_limit">
            Entry limit per user <span aria-hidden="true">*</span>
          </Label>
          <Input
            id="entry_limit"
            name="entry_limit"
            type="number"
            min={1}
            max={20}
            step={1}
            required
            value={form.entry_limit || ""}
            aria-invalid={Boolean(errors.entry_limit)}
            aria-describedby="limit-help limit-error"
            disabled={mutation.isPending}
            onChange={(e) =>
              setForm((f) => ({ ...f, entry_limit: Number(e.target.value) }))
            }
          />
          <p id="limit-help" className="text-xs text-muted-foreground">
            1 to 20. Pending, returned and approved entries count toward this
            limit. You cannot reduce it below an existing member&apos;s entries.
          </p>
          {errors.entry_limit && (
            <p id="limit-error" className="text-xs text-destructive">
              {errors.entry_limit}
            </p>
          )}
        </div>
        <div className="flex items-center gap-3">
          <Switch
            id="active"
            checked={form.is_active}
            onCheckedChange={(v) => setForm((f) => ({ ...f, is_active: v }))}
            disabled={mutation.isPending}
          />
          <Label htmlFor="active">Available for new submissions</Label>
        </div>
        {mutation.error && (
          <p role="alert" className="text-sm text-destructive">
            {managementError(mutation.error)}
          </p>
        )}
        <FormActions
          changes={changes}
          editing={Boolean(row)}
          pending={mutation.isPending}
          saved={mutation.isSuccess}
        >
          <div className="flex justify-end gap-3 border-t pt-5">
            <Button
              type="button"
              variant="outline"
              disabled={mutation.isPending}
              onClick={() => confirmLeave(() => router.push(base))}
            >
              Cancel
            </Button>
            <Button type="submit" loading={mutation.isPending}>
              Save category
            </Button>
          </div>
        </FormActions>
      </form>
    </CatalogEditorSection>
  )
}
