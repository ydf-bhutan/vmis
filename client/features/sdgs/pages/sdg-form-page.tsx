"use client"

import { PageTitle } from "@/components/page-title"
import {
  CATALOG_NAME_MAX_LENGTH,
  CATALOG_DESCRIPTION_MAX_LENGTH,
} from "@/features/catalog-management/lib/catalog-limits"
import { CatalogCharacterCount } from "@/features/catalog-management/components/catalog-character-count"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Globe } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  opportunityCatalogKeys,
  saveOpportunityCatalogRecord,
} from "@/features/opportunity-catalogs/api/catalog-api"
import { useOpportunityCatalogRecord } from "@/features/opportunity-catalogs/hooks/use-opportunity-catalog"
import type { Sdg } from "@/features/sdgs/types/sdg"

const schema = z.object({
  name: z
    .string()
    .trim()
    .min(1, "Enter an SDG name.")
    .max(CATALOG_NAME_MAX_LENGTH, "Name must be 255 characters or fewer."),
  description: z
    .string()
    .trim()
    .max(
      CATALOG_DESCRIPTION_MAX_LENGTH,
      "Description must be 10,000 characters or fewer."
    ),
})

function Form({ sdg }: { sdg?: Sdg }) {
  const router = useRouter()
  const queryClient = useQueryClient()
  const [name, setName] = useState(sdg?.name ?? "")
  const [description, setDescription] = useState(sdg?.description ?? "")
  const [errors, setErrors] = useState<{ name?: string; description?: string }>(
    {}
  )
  const saveMutation = useMutation({
    mutationFn: (input: { name: string; description: string | null }) =>
      saveOpportunityCatalogRecord("sdgs", input, sdg?.id),
    onSuccess: async () => {
      toast.success(sdg ? "SDG updated." : "SDG created.")
      await queryClient.invalidateQueries({
        queryKey: opportunityCatalogKeys.all("sdgs"),
      })
      router.push("/dashboard/sdgs")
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
    saveMutation.mutate({
      name: result.data.name,
      description: result.data.description || null,
    })
  }

  return (
    <form noValidate onSubmit={submit} className="mt-7 space-y-5">
      <div className="space-y-2">
        <Label htmlFor="sdg-name">
          SDG Name{" "}
          <span className="text-destructive" aria-hidden="true">
            *
          </span>
        </Label>
        <Input
          id="sdg-name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          maxLength={CATALOG_NAME_MAX_LENGTH}
          required
          disabled={saveMutation.isPending}
          aria-invalid={Boolean(errors.name)}
          aria-describedby={errors.name ? "sdg-name-error" : undefined}
          className="bg-card"
        />
        <CatalogCharacterCount
          value={name}
          maxLength={CATALOG_NAME_MAX_LENGTH}
        />
        {errors.name && (
          <FieldError id="sdg-name-error">{errors.name}</FieldError>
        )}
      </div>
      <div className="space-y-2">
        <Label htmlFor="sdg-description">
          SDG Description{" "}
          <span className="text-muted-foreground">(optional)</span>
        </Label>
        <Textarea
          id="sdg-description"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
          rows={6}
          disabled={saveMutation.isPending}
          aria-invalid={Boolean(errors.description)}
          aria-describedby="sdg-description-help"
          className="resize-y bg-card"
        />
        <div id="sdg-description-help">
          {errors.description && <FieldError>{errors.description}</FieldError>}
          <CatalogCharacterCount
            value={description}
            maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
            plainText
          />
        </div>
      </div>
      <FormActions
        changes={changes}
        editing={Boolean(sdg)}
        pending={saveMutation.isPending}
        saved={saveMutation.isSuccess}
      >
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            nativeButton={false}
            render={<Link href="/dashboard/sdgs" />}
            variant="outline"
            disabled={saveMutation.isPending}
          >
            Cancel
          </Button>
          <Button type="submit" disabled={saveMutation.isPending}>
            {saveMutation.isPending ? "Saving…" : "Add SDG"}
          </Button>
        </div>
      </FormActions>
    </form>
  )
}

function Content({ mode, id }: { mode: "create" | "edit"; id?: string }) {
  const query = useOpportunityCatalogRecord<Sdg>(
    "sdgs",
    mode === "edit" ? id : undefined
  )
  if (mode === "edit" && query.isPending)
    return (
      <main
        role="status"
        aria-label="Loading SDG"
        className="mx-auto max-w-[900px] space-y-4 p-5 sm:p-7"
      >
        <Skeleton className="h-8 w-32" />
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-36 w-full" />
      </main>
    )
  if (mode === "edit" && query.isError)
    return (
      <main className="mx-auto max-w-[900px] p-5 sm:p-7">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/sdgs" />}
        >
          <ArrowLeft className="size-4" />
          Back
        </Button>
        <div role="alert" className="mt-6 rounded-lg border bg-card p-5">
          <PageTitle>SDG unavailable</PageTitle>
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
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-10">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/sdgs" />}
        variant="outline"
        size="sm"
        className="mb-5 gap-2 bg-card"
      >
        <ArrowLeft className="size-3.5" />
        Back
      </Button>
      <PageTitle icon={Globe}>
        {mode === "edit" ? "Edit SDG" : "Add SDG"}
      </PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        {mode === "edit"
          ? `Update ${query.data!.name}.`
          : "Create a Sustainable Development Goal."}
      </p>
      <Form
        key={query.data?.id ?? "new"}
        sdg={mode === "edit" ? query.data! : undefined}
      />
    </main>
  )
}

export function SdgFormPage({ mode }: { mode: "create" | "edit" }) {
  const params = useParams<{ sdgId: string }>()
  const permissions =
    mode === "edit" ? ["sdgs.read", "sdgs.update"] : "sdgs.create"
  return (
    <PermissionGate permissions={permissions}>
      <Content mode={mode} id={mode === "edit" ? params.sdgId : undefined} />
    </PermissionGate>
  )
}
