"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, BadgeCheck, BriefcaseBusiness, Shapes } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  catalogKeys,
  deleteCatalogRecord,
  saveCatalogRecord,
} from "../api/catalog-api"
import { useCatalogRecord } from "../hooks/use-catalog"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  catalogConfig,
  type CatalogInput,
  type CatalogKind,
  type CatalogRecord,
} from "../types/catalog"

function Form({ kind, record }: { kind: CatalogKind; record?: CatalogRecord }) {
  const config = catalogConfig[kind]
  const Icon =
    kind === "event-types"
      ? Shapes
      : kind === "occupations"
        ? BriefcaseBusiness
        : BadgeCheck
  const router = useRouter()
  const queryClient = useQueryClient()
  const access = usePermissions()
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [name, setName] = useState(record?.name ?? "")
  const [description, setDescription] = useState(record?.description ?? "")
  const [errors, setErrors] = useState<{ name?: string; description?: string }>(
    {}
  )
  const schema = z.object({
    name: z
      .string()
      .trim()
      .min(1, `${config.singular} name is required.`)
      .max(
        config.maxNameLength,
        `Name must be ${config.maxNameLength} characters or fewer.`
      ),
    description: z
      .string()
      .trim()
      .max(10000, "Description must be 10,000 characters or fewer."),
  })
  const mutation = useMutation({
    mutationFn: (input: CatalogInput) =>
      saveCatalogRecord(kind, input, record?.id),
    onSuccess: async () => {
      toast.success(`${config.singular} ${record ? "updated" : "created"}.`)
      await queryClient.invalidateQueries({ queryKey: catalogKeys.all(kind) })
      router.push(`/dashboard/${kind}`)
    },
    onError: (error) => toast.error(error.message),
  })
  const deleteMutation = useMutation({
    mutationFn: () => deleteCatalogRecord(kind, record!.id),
    onSuccess: async () => {
      toast.success(`${config.singular} deleted.`)
      await queryClient.invalidateQueries({ queryKey: catalogKeys.all(kind) })
      router.push(`/dashboard/${kind}`)
    },
    onError: (error) => toast.error(error.message),
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (mutation.isPending) return
    const result = schema.safeParse({ name, description })
    if (!result.success) {
      const fields = result.error.flatten().fieldErrors
      setErrors({
        name: fields.name?.[0],
        description: fields.description?.[0],
      })
      return
    }
    setErrors({})
    mutation.mutate({
      name: result.data.name,
      description: result.data.description || null,
    })
  }

  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href={`/dashboard/${kind}`} />}
      >
        <ArrowLeft className="size-4" />
        Back
      </Button>
      <h1 className="mt-6 flex items-center gap-2 text-xl font-semibold tracking-tight sm:text-2xl">
        <Icon className="size-5 shrink-0" />
        {record ? "Edit" : "Add"} {config.singular}
      </h1>
      <p className="mt-1 text-sm text-muted-foreground">
        {record
          ? `Update this ${config.singular.toLowerCase()}'s name and description.`
          : `Create a new ${config.singular.toLowerCase()} for the catalog.`}
      </p>
      <form className="mt-8 space-y-5" onSubmit={submit} noValidate>
        <div className="space-y-2">
          <Label htmlFor="catalog-name">
            {config.singular} Name{" "}
            <span className="text-destructive" aria-hidden="true">
              *
            </span>
          </Label>
          <Input
            id="catalog-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={config.maxNameLength}
            required
            aria-invalid={Boolean(errors.name)}
            aria-describedby={errors.name ? "catalog-name-error" : undefined}
            disabled={mutation.isPending}
            placeholder="Name"
            className="bg-card"
          />
          {errors.name && (
            <FieldError id="catalog-name-error">{errors.name}</FieldError>
          )}
        </div>
        <div className="space-y-2">
          <Label htmlFor="catalog-description">
            {config.singular} Description
          </Label>
          <Textarea
            id="catalog-description"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            maxLength={10000}
            rows={6}
            aria-invalid={Boolean(errors.description)}
            aria-describedby="catalog-description-help"
            disabled={mutation.isPending}
            placeholder={`Describe this ${config.singular.toLowerCase()} (optional)`}
            className="min-h-36 resize-y bg-card"
          />
          <div id="catalog-description-help">
            {errors.description && (
              <FieldError>{errors.description}</FieldError>
            )}
            <p className="text-xs text-muted-foreground">
              Plain text · {description.length.toLocaleString()} / 10,000
              characters
            </p>
          </div>
        </div>
        {mutation.isError && (
          <p role="alert" className="text-sm text-destructive">
            {mutation.error.message}
          </p>
        )}
        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          {record && access.can(`${config.permission}.delete`) && (
            <Button
              type="button"
              variant="destructive"
              className="sm:mr-auto"
              disabled={mutation.isPending || deleteMutation.isPending}
              onClick={() => {
                deleteMutation.reset()
                setConfirmDelete(true)
              }}
            >
              Delete {config.singular}
            </Button>
          )}
          <Button
            type="button"
            variant="outline"
            disabled={mutation.isPending || deleteMutation.isPending}
            onClick={() => router.push(`/dashboard/${kind}`)}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            disabled={mutation.isPending || deleteMutation.isPending}
          >
            {mutation.isPending ? "Saving…" : record ? "Save Changes" : "Add"}
          </Button>
        </div>
      </form>
      <AlertDialog
        open={confirmDelete}
        onOpenChange={(open) => {
          if (!open && !deleteMutation.isPending) setConfirmDelete(false)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete {config.singular}?</AlertDialogTitle>
            <AlertDialogDescription className="wrap-anywhere">
              Permanently delete “{record?.name}”? This cannot be undone.
            </AlertDialogDescription>
            {deleteMutation.isError && (
              <p role="alert" className="text-sm text-destructive">
                {deleteMutation.error.message}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={deleteMutation.isPending}
                onClick={() => setConfirmDelete(false)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={deleteMutation.isPending}
                onClick={() => deleteMutation.mutate()}
              >
                {deleteMutation.isPending ? "Deleting…" : "Delete"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}

function Content({ kind, recordId }: { kind: CatalogKind; recordId?: string }) {
  const query = useCatalogRecord(kind, recordId)
  if (!recordId) return <Form kind={kind} />
  if (query.isPending)
    return (
      <main
        role="status"
        aria-label="Loading record"
        className="mx-auto max-w-[900px] space-y-6 p-5 sm:p-7"
      >
        <Skeleton className="h-9 w-24" />
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-40 w-full" />
      </main>
    )
  if (query.isError)
    return (
      <main className="mx-auto max-w-[900px] p-5 sm:p-7">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href={`/dashboard/${kind}`} />}
        >
          <ArrowLeft className="size-4" />
          Back
        </Button>
        <div role="alert" className="mt-6 rounded-lg border bg-card p-5">
          <h1 className="font-semibold">
            {catalogConfig[kind].singular} unavailable
          </h1>
          <p className="mt-2 text-sm text-muted-foreground">
            {query.error.message}
          </p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => void query.refetch()}
          >
            Retry
          </Button>
        </div>
      </main>
    )
  return <Form key={query.data.id} kind={kind} record={query.data} />
}

export function CatalogFormPage({
  kind,
  recordId,
}: {
  kind: CatalogKind
  recordId?: string
}) {
  const permission = catalogConfig[kind].permission
  return (
    <PermissionGate
      permissions={
        recordId
          ? [`${permission}.read`, `${permission}.update`]
          : `${permission}.create`
      }
    >
      <Content
        key={`${kind}:${recordId ?? "new"}`}
        kind={kind}
        recordId={recordId}
      />
    </PermissionGate>
  )
}
