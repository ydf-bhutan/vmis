"use client"

import { PageTitle } from "@/components/page-title"
import {
  CATALOG_NAME_MAX_LENGTH,
  CATALOG_DESCRIPTION_MAX_LENGTH,
} from "@/features/catalog-management/lib/catalog-limits"
import { CatalogCharacterCount } from "@/features/catalog-management/components/catalog-character-count"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, BadgeCheck, BriefcaseBusiness, Shapes } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { confirmLeave } from "@/lib/leave-guard"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { catalogKeys, saveCatalogRecord } from "../api/catalog-api"
import { useCatalogRecord } from "../hooks/use-catalog"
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
      .max(
        CATALOG_DESCRIPTION_MAX_LENGTH,
        "Description must be 10,000 characters or fewer."
      ),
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
  const changes = useFormChanges({ name, description }, (values) => {
    setName(values.name)
    setDescription(values.description)
    setErrors({})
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
      <PageTitle icon={Icon} className="mt-6">
        {record ? "Edit" : "Add"} {config.singular}
      </PageTitle>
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
          <CatalogCharacterCount
            value={name}
            maxLength={CATALOG_NAME_MAX_LENGTH}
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
            maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
            rows={6}
            aria-invalid={Boolean(errors.description)}
            aria-describedby="catalog-description-help"
            disabled={mutation.isPending}
            placeholder={`Describe this ${config.singular.toLowerCase()} (optional)`}
            className="resize-y bg-card"
          />
          <div id="catalog-description-help">
            {errors.description && (
              <FieldError>{errors.description}</FieldError>
            )}
            <CatalogCharacterCount
              value={description}
              maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
              plainText
            />
          </div>
        </div>
        {mutation.isError && (
          <p role="alert" className="text-sm text-destructive">
            {mutation.error.message}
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
              onClick={() =>
                confirmLeave(() => router.push(`/dashboard/${kind}`))
              }
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Saving…" : "Add"}
            </Button>
          </div>
        </FormActions>
      </form>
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
          <PageTitle>{catalogConfig[kind].singular} unavailable</PageTitle>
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
