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
import { ArrowLeft, Building2 } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { plainTextToDescriptionHtml } from "@/lib/description"
import { Textarea } from "@/components/ui/textarea"
import { useOrganizationTypes } from "@/features/organization-types/hooks/use-organization-types"
import { saveOrganizationType } from "@/features/organization-types/api/organization-types-api"
import type { OrganizationType } from "@/features/organization-types/types/organization-type"

function OrganizationTypeForm({
  organizationType,
}: {
  organizationType?: OrganizationType
}) {
  const router = useRouter()
  const [name, setName] = useState(organizationType?.name ?? "")
  const [description, setDescription] = useState(
    organizationType?.description ?? ""
  )
  const [error, setError] = useState("")
  const [fieldErrors, setFieldErrors] = useState<{
    name?: string
    description?: string
  }>({})
  const [saving, setSaving] = useState(false)

  const [saved, setSaved] = useState(false)
  const changes = useFormChanges({ name, description }, (values) => {
    setName(values.name)
    setDescription(values.description)
    setError("")
    setFieldErrors({})
  })

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    setFieldErrors({})
    const validation = z
      .object({
        name: z
          .string()
          .trim()
          .min(1, "Enter an organization / institution type name.")
          .max(
            CATALOG_NAME_MAX_LENGTH,
            "Name must be 255 characters or fewer."
          ),
        description: z
          .string()
          .max(
            CATALOG_DESCRIPTION_MAX_LENGTH,
            "Description must be 10,000 characters or fewer."
          ),
      })
      .safeParse({ name, description })
    if (!validation.success) {
      const nextErrors: typeof fieldErrors = {}
      for (const issue of validation.error.issues) {
        const field = issue.path[0] as keyof typeof nextErrors
        nextErrors[field] ??= issue.message
      }
      setFieldErrors(nextErrors)
      return
    }
    setSaving(true)
    try {
      await saveOrganizationType(
        {
          name,
          description,
          descriptionHtml: plainTextToDescriptionHtml(description),
        },
        organizationType?.id
      )
      toast.success(
        organizationType
          ? "Organization / Institution type updated."
          : "Organization / Institution type added."
      )
      setSaved(true)
      router.push("/dashboard/organization-types")
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Unable to save this organization / institution type. Please try again."
      )
      setSaving(false)
    }
  }

  return (
    <form noValidate onSubmit={submit} className="mt-7 space-y-5">
      <div className="space-y-2">
        <Label htmlFor="organization-type-name">Type Name</Label>
        <Input
          id="organization-type-name"
          name="name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="e.g., School or Civil Society Organization / Institution"
          required
          maxLength={CATALOG_NAME_MAX_LENGTH}
          aria-invalid={Boolean(fieldErrors.name)}
          aria-describedby={
            fieldErrors.name ? "organization-type-name-error" : undefined
          }
          className="bg-card"
        />
        <CatalogCharacterCount
          value={name}
          maxLength={CATALOG_NAME_MAX_LENGTH}
        />
        {fieldErrors.name ? (
          <p
            id="organization-type-name-error"
            role="alert"
            className="text-sm text-destructive"
          >
            {fieldErrors.name}
          </p>
        ) : null}
      </div>
      <div className="space-y-2">
        <Label htmlFor="organization-type-description">
          Type Description{" "}
          <span className="text-muted-foreground">(optional)</span>
        </Label>
        <Textarea
          id="organization-type-description"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          placeholder="Describe the organizations / institutions that belong to this type."
          rows={6}
          maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
          aria-invalid={Boolean(fieldErrors.description)}
          aria-describedby={
            fieldErrors.description
              ? "organization-type-description-error"
              : undefined
          }
          className="resize-y bg-card"
        />
        <CatalogCharacterCount
          value={description}
          maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
          plainText
        />
        {fieldErrors.description ? (
          <p
            id="organization-type-description-error"
            role="alert"
            className="text-sm text-destructive"
          >
            {fieldErrors.description}
          </p>
        ) : null}
      </div>
      {error ? (
        <p
          id="organization-type-form-error"
          role="alert"
          className="text-sm text-destructive"
        >
          {error}
        </p>
      ) : null}
      <FormActions
        changes={changes}
        editing={Boolean(organizationType)}
        pending={saving}
        saved={saved}
      >
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            nativeButton={false}
            render={<Link href="/dashboard/organization-types" />}
            variant="outline"
            className="bg-card"
          >
            Cancel
          </Button>
          <Button
            type="submit"
            disabled={saving}
            className="bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
          >
            {saving ? "Saving..." : "Add Type"}
          </Button>
        </div>
      </FormActions>
    </form>
  )
}

export function OrganizationTypeFormPage({
  mode,
}: {
  mode: "create" | "edit"
}) {
  const params = useParams<{ typeId: string }>()
  const organizationTypes = useOrganizationTypes()
  const organizationType =
    mode === "edit"
      ? organizationTypes?.find((item) => item.id === params.typeId)
      : undefined
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-10">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/organization-types" />}
        variant="outline"
        size="sm"
        className="mb-5 gap-2 bg-card"
      >
        <ArrowLeft className="size-3.5" />
        Back
      </Button>
      {mode === "edit" && organizationTypes === null ? (
        <div
          role="status"
          aria-label="Loading organization / institution type"
          className="space-y-4"
        >
          <Skeleton className="h-7 w-40" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-36 w-full" />
        </div>
      ) : mode === "edit" && !organizationType ? (
        <div>
          <PageTitle>Organization / Institution type not found</PageTitle>
          <p className="mt-2 text-sm text-muted-foreground">
            This organization/institution type is unavailable.
          </p>
        </div>
      ) : (
        <>
          <PageTitle icon={Building2}>
            {mode === "edit"
              ? "Edit Organization / Institution Type"
              : "Add Organization / Institution Type"}
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {mode === "edit"
              ? "Update this type’s name and description."
              : "Create a type to classify organizations / institutions."}
          </p>
          <OrganizationTypeForm
            key={organizationType?.id ?? "new"}
            organizationType={organizationType}
          />
        </>
      )}
    </main>
  )
}
