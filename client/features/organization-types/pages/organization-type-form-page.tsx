"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { ArrowLeft, Building2 } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { plainTextToDescriptionHtml } from "@/lib/description"
import { Textarea } from "@/components/ui/textarea"
import { ConfirmDeleteDialog } from "@/features/dashboard/components/confirm-delete-dialog"
import { useOrganizationTypes } from "@/features/organization-types/hooks/use-organization-types"
import {
  updateOrganizationTypeStatus,
  saveOrganizationType,
} from "@/features/organization-types/api/organization-types-api"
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
  const [deleteOpen, setDeleteOpen] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    setFieldErrors({})
    const validation = z
      .object({
        name: z
          .string()
          .trim()
          .min(1, "Enter an organization type name.")
          .max(100, "Organization type name must be 100 characters or fewer."),
        description: z
          .string()
          .max(1500, "Description must be 1,500 characters or fewer."),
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
          ? "Organization type updated."
          : "Organization type added."
      )
      router.push("/dashboard/organization-types")
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Unable to save this organization type. Please try again."
      )
      setSaving(false)
    }
  }

  async function remove() {
    if (!organizationType) return
    try {
      await updateOrganizationTypeStatus(organizationType.id, false)
      toast.success("Organization type deactivated.")
      router.push("/dashboard/organization-types")
    } catch {
      toast.error(
        "Unable to deactivate this organization type. Please try again."
      )
    }
  }

  return (
    <form noValidate onSubmit={submit} className="mt-7 space-y-5">
      <div className="space-y-2">
        <Label htmlFor="organization-type-name">Organization Type Name</Label>
        <Input
          id="organization-type-name"
          name="name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="Name"
          required
          maxLength={100}
          aria-invalid={Boolean(fieldErrors.name)}
          aria-describedby={
            fieldErrors.name ? "organization-type-name-error" : undefined
          }
          className="h-10 bg-card"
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
          Cluster Type Description{" "}
          <span className="text-muted-foreground">(optional)</span>
        </Label>
        <Textarea
          id="organization-type-description"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          placeholder="e.g., admin can create, delete, edit and update the event"
          rows={6}
          maxLength={1500}
          aria-invalid={Boolean(fieldErrors.description)}
          aria-describedby={
            fieldErrors.description
              ? "organization-type-description-error"
              : undefined
          }
          className="min-h-52 resize-y bg-card"
        />
        <p className="text-right text-sm text-muted-foreground">
          {description.length}/1500
        </p>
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
      <div className="flex items-center justify-between gap-2">
        {organizationType ? (
          <Button
            type="button"
            variant="destructive"
            onClick={() => setDeleteOpen(true)}
          >
            Deactivate organization type
          </Button>
        ) : (
          <span />
        )}
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            nativeButton={false}
            render={<Link href="/dashboard/organization-types" />}
            variant="outline"
            className="h-9 bg-card"
          >
            Cancel
          </Button>
          <Button
            type="submit"
            disabled={saving}
            className="h-9 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
          >
            {saving
              ? "Saving..."
              : organizationType
                ? "Save Changes"
                : "Add Organization Type"}
          </Button>
        </div>
      </div>
      <p className="text-xs text-muted-foreground">
        Changes are saved in VMIS.
      </p>
      <ConfirmDeleteDialog
        target={
          deleteOpen && organizationType
            ? { id: organizationType.id, name: organizationType.name }
            : null
        }
        onCancel={() => setDeleteOpen(false)}
        onConfirm={() => {
          void remove()
        }}
        title="Deactivate this organization type?"
        description="It will remain in existing records and become unavailable for new registrations."
        confirmLabel="Deactivate"
      />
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
          aria-label="Loading Organization Type Management"
          className="space-y-4"
        >
          <Skeleton className="h-7 w-40" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-36 w-full" />
        </div>
      ) : mode === "edit" && !organizationType ? (
        <div>
          <h1 className="text-xl font-semibold">Organization type not found</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            This organization type is unavailable.
          </p>
        </div>
      ) : (
        <>
          <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
            <Building2 className="size-5" />
            {mode === "edit"
              ? "Edit Organization Type"
              : "Add Organization Type"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {mode === "edit"
              ? "Update the name and description of this organization type."
              : "Enter the name and description of the organization type."}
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
