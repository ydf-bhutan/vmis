"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Goal } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { ConfirmDeleteDialog } from "@/features/dashboard/components/confirm-delete-dialog"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { deleteOpportunityCatalogRecord, opportunityCatalogKeys, saveOpportunityCatalogRecord } from "@/features/opportunity-catalogs/api/catalog-api"
import { useOpportunityCatalogRecord } from "@/features/opportunity-catalogs/hooks/use-opportunity-catalog"
import type { FocusArea } from "@/features/focus-areas/types/focus-area"

const schema = z.object({
  name: z.string().trim().min(1, "Enter a focus area name.").max(120, "Name must be 120 characters or fewer."),
  description: z.string().trim().max(1500, "Description must be 1,500 characters or fewer."),
})

function Form({ area }: { area?: FocusArea }) {
  const router = useRouter()
  const queryClient = useQueryClient()
  const access = usePermissions()
  const [name, setName] = useState(area?.name ?? "")
  const [description, setDescription] = useState(area?.description ?? "")
  const [errors, setErrors] = useState<{ name?: string; description?: string }>({})
  const [deleteOpen, setDeleteOpen] = useState(false)
  const saveMutation = useMutation({
    mutationFn: (input: { name: string; description: string | null }) => saveOpportunityCatalogRecord("focus-areas", input, area?.id),
    onSuccess: async () => { toast.success(area ? "Focus area updated." : "Focus area created."); await queryClient.invalidateQueries({ queryKey: opportunityCatalogKeys.all("focus-areas") }); router.push("/dashboard/focus-areas") },
    onError: (error) => toast.error(error.message),
  })
  const deleteMutation = useMutation({
    mutationFn: () => deleteOpportunityCatalogRecord("focus-areas", area!.id),
    onSuccess: async () => { toast.success("Focus area deleted."); await queryClient.invalidateQueries({ queryKey: opportunityCatalogKeys.all("focus-areas") }); router.push("/dashboard/focus-areas") },
    onError: (error) => toast.error(error.message),
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const result = schema.safeParse({ name, description })
    if (!result.success) { const fields = result.error.flatten().fieldErrors; setErrors({ name: fields.name?.[0], description: fields.description?.[0] }); return }
    setErrors({})
    saveMutation.mutate({ name: result.data.name, description: result.data.description || null })
  }

  return (
    <form noValidate onSubmit={submit} className="mt-7 space-y-5">
      <div className="space-y-2"><Label htmlFor="focus-area-name">Focus Area Name <span className="text-destructive" aria-hidden="true">*</span></Label><Input id="focus-area-name" value={name} onChange={(event) => setName(event.target.value)} maxLength={120} required disabled={saveMutation.isPending} aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "focus-area-name-error" : undefined} className="h-10 bg-card" />{errors.name && <FieldError id="focus-area-name-error">{errors.name}</FieldError>}</div>

      <div className="space-y-2"><Label htmlFor="focus-area-description">Focus Area Description <span className="text-muted-foreground">(optional)</span></Label><Textarea id="focus-area-description" value={description} onChange={(event) => setDescription(event.target.value)} maxLength={1500} rows={6} disabled={saveMutation.isPending} aria-invalid={Boolean(errors.description)} aria-describedby="focus-area-description-help" className="min-h-52 resize-y bg-card" /><div id="focus-area-description-help">{errors.description && <FieldError>{errors.description}</FieldError>}<p className="text-right text-xs text-muted-foreground">Plain text · {description.length}/1500 characters</p></div></div>
      <div className="flex items-center justify-between gap-2">{area && access.can("focus_areas.delete") ? <Button type="button" variant="destructive" disabled={deleteMutation.isPending} onClick={() => setDeleteOpen(true)}>Delete Focus Area</Button> : <span />}<div className="flex justify-end gap-2"><Button type="button" nativeButton={false} render={<Link href="/dashboard/focus-areas" />} variant="outline" disabled={saveMutation.isPending}>Cancel</Button><Button type="submit" disabled={saveMutation.isPending}>{saveMutation.isPending ? "Saving…" : area ? "Save Changes" : "Add Focus Area"}</Button></div></div>
      <ConfirmDeleteDialog target={deleteOpen && area ? { id: area.id, name: area.name } : null} onCancel={() => setDeleteOpen(false)} onConfirm={() => { if (area) deleteMutation.mutate() }} title="Delete focus area?" description={`Permanently delete “${area?.name}”? Records referenced by another table cannot be deleted.`} />
    </form>
  )
}

function Content({ mode, id }: { mode: "create" | "edit"; id?: string }) {
  const query = useOpportunityCatalogRecord<FocusArea>("focus-areas", mode === "edit" ? id : undefined)
  if (mode === "edit" && query.isPending) return <main role="status" aria-label="Loading focus area" className="mx-auto max-w-[900px] space-y-4 p-5 sm:p-7"><Skeleton className="h-8 w-32" /><Skeleton className="h-10 w-full" /><Skeleton className="h-36 w-full" /></main>
  if (mode === "edit" && query.isError) return <main className="mx-auto max-w-[900px] p-5 sm:p-7"><Button variant="outline" nativeButton={false} render={<Link href="/dashboard/focus-areas" />}><ArrowLeft className="size-4" />Back</Button><div role="alert" className="mt-6 rounded-lg border bg-card p-5"><h1 className="font-semibold">Focus area unavailable</h1><p className="mt-2 text-sm text-muted-foreground">{query.error.message}</p><Button variant="outline" className="mt-3" onClick={() => void query.refetch()}>Retry</Button></div></main>
  return <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-10"><Button nativeButton={false} render={<Link href="/dashboard/focus-areas" />} variant="outline" size="sm" className="mb-5 gap-2 bg-card"><ArrowLeft className="size-3.5" />Back</Button><h1 className="flex items-center gap-2 text-xl font-medium tracking-tight"><Goal className="size-5" />{mode === "edit" ? "Edit Focus Area" : "Add Focus Area"}</h1><p className="mt-1 text-sm text-muted-foreground">{mode === "edit" ? `Update ${query.data!.name}.` : "Create a focus area."}</p><Form key={query.data?.id ?? "new"} area={mode === "edit" ? query.data! : undefined} /></main>
}

export function FocusAreaFormPage({ mode }: { mode: "create" | "edit" }) {
  const params = useParams<{ areaId: string }>()
  const permissions = mode === "edit" ? ["focus_areas.read", "focus_areas.update"] : "focus_areas.create"
  return <PermissionGate permissions={permissions}><Content mode={mode} id={mode === "edit" ? params.areaId : undefined} /></PermissionGate>
}
