"use client"

import { PageTitle } from "@/components/page-title"
import {
  CATALOG_NAME_MAX_LENGTH,
  CATALOG_DESCRIPTION_MAX_LENGTH,
} from "@/features/catalog-management/lib/catalog-limits"
import { CatalogCharacterCount } from "@/features/catalog-management/components/catalog-character-count"

import { useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { z } from "zod"
import { toast } from "sonner"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { ArrowLeft, Folder } from "lucide-react"

import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import {
  createResourceCategory,
  updateResourceCategory,
  updateResourceCategoryStatus,
} from "@/features/resource-categories/api/resource-categories-api"
import { resourceCategoryKeys } from "@/features/resource-categories/api/query-keys"
import { useResourceCategory } from "@/features/resource-categories/hooks/use-resource-categories"

const categorySchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, "Resource category name is required.")
    .max(CATALOG_NAME_MAX_LENGTH, "Name must be 255 characters or fewer."),
  description: z
    .string()
    .trim()
    .max(
      CATALOG_DESCRIPTION_MAX_LENGTH,
      "Description must be 10,000 characters or fewer."
    ),
})

type Props = { categoryId?: string }

export function ResourceCategoryFormPage({ categoryId }: Props) {
  const isEdit = Boolean(categoryId)
  const router = useRouter()
  const queryClient = useQueryClient()
  const categoryQuery = useResourceCategory(categoryId ?? "")
  const [hydratedCategory, setHydratedCategory] = useState<string | null>(null)
  const [name, setName] = useState("")
  const [description, setDescription] = useState("")
  const [isActive, setIsActive] = useState(true)
  const [errors, setErrors] = useState<{ name?: string; description?: string }>(
    {}
  )

  const changes = useFormChanges({ name, description, isActive }, (values) => {
    setName(values.name)
    setDescription(values.description)
    setIsActive(values.isActive)
    setErrors({})
  })

  if (categoryQuery.data && hydratedCategory !== categoryQuery.data.id) {
    const category = categoryQuery.data
    setName(category.name)
    setDescription(category.description ?? "")
    setIsActive(category.is_active)
    changes.markSaved({
      name: category.name,
      description: category.description ?? "",
      isActive: category.is_active,
    })
    setHydratedCategory(category.id)
  }

  const saveMutation = useMutation({
    mutationFn: async (values: {
      name: string
      description: string | null
      isActive: boolean
    }) => {
      if (!categoryId)
        return createResourceCategory({
          name: values.name,
          description: values.description,
        })
      const saved = await updateResourceCategory(categoryId, {
        name: values.name,
        description: values.description,
      })
      if (saved.is_active !== values.isActive) {
        return updateResourceCategoryStatus(categoryId, values.isActive)
      }
      return saved
    },
    onSuccess: async () => {
      toast.success(
        isEdit ? "Resource category updated." : "Resource category created."
      )
      await queryClient.invalidateQueries({
        queryKey: resourceCategoryKeys.all,
      })
      router.push("/dashboard/resource-categories")
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not save the resource category."
      ),
  })

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const result = categorySchema.safeParse({ name, description })
    if (!result.success) {
      const nextErrors: { name?: string; description?: string } = {}
      for (const issue of result.error.issues) {
        const field = issue.path[0] as keyof typeof nextErrors
        nextErrors[field] ??= issue.message
      }
      setErrors(nextErrors)
      return
    }
    setErrors({})
    saveMutation.mutate({
      name: result.data.name,
      description: result.data.description || null,
      isActive,
    })
  }

  if (
    isEdit &&
    (categoryQuery.isPending ||
      (categoryQuery.data && hydratedCategory !== categoryId))
  ) {
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <Skeleton className="mb-6 h-8 w-24" />
        <Skeleton className="mb-2 h-7 w-72" />
        <Skeleton className="mb-8 h-4 w-96 max-w-full" />
        <div className="space-y-6 rounded-xl border border-border bg-card p-5 sm:p-7">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-40 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      </main>
    )
  }

  if (isEdit && (categoryQuery.isError || !categoryQuery.data)) {
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/resource-categories" />}
        >
          <ArrowLeft data-icon="inline-start" /> Back to resource categories
        </Button>
        <div
          role="alert"
          className="mt-6 rounded-lg border border-border bg-card p-5"
        >
          <PageTitle>Resource category unavailable</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            This category could not be loaded.
          </p>
          {categoryQuery.isError ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => void categoryQuery.refetch()}
              className="mt-2 h-auto p-0"
            >
              Try again
            </Button>
          ) : null}
        </div>
      </main>
    )
  }

  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href="/dashboard/resource-categories" />}
      >
        <ArrowLeft data-icon="inline-start" /> Back
      </Button>

      <div className="mt-6 mb-6">
        <PageTitle icon={Folder}>
          {" "}
          {isEdit ? "Edit Resource Category" : "Add Resource Category"}
        </PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          {isEdit
            ? "Update this category’s name, description, or availability."
            : "Create a category to help organize volunteer resources."}
        </p>
      </div>

      <form onSubmit={handleSubmit} noValidate className="space-y-5">
        <div className="space-y-6">
          <div className="space-y-2">
            <Label htmlFor="resource-category-name">
              Resource Category Name <span aria-hidden="true">*</span>
            </Label>
            <Input
              id="resource-category-name"
              maxLength={CATALOG_NAME_MAX_LENGTH}
              value={name}
              onChange={(event) => {
                setName(event.target.value)
                setErrors((current) => ({ ...current, name: undefined }))
              }}
              placeholder="e.g. Policies & Guidelines"
              aria-invalid={Boolean(errors.name)}
              aria-describedby={
                errors.name ? "resource-category-name-error" : undefined
              }
              autoComplete="off"
              className="bg-card"
            />
            <CatalogCharacterCount
              value={name}
              maxLength={CATALOG_NAME_MAX_LENGTH}
            />
            {errors.name ? (
              <FieldError id="resource-category-name-error">
                {errors.name}
              </FieldError>
            ) : null}
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between gap-3">
              <Label htmlFor="resource-category-description">
                Description{" "}
                <span className="font-normal text-muted-foreground">
                  (optional)
                </span>
              </Label>
            </div>
            <Textarea
              id="resource-category-description"
              value={description}
              onChange={(event) => {
                setDescription(event.target.value)
                setErrors((current) => ({ ...current, description: undefined }))
              }}
              placeholder="Describe what belongs in this resource category."
              rows={6}
              maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
              aria-invalid={Boolean(errors.description)}
              aria-describedby={
                errors.description
                  ? "resource-category-description-error"
                  : undefined
              }
              className="resize-y bg-card"
            />
            <CatalogCharacterCount
              value={description}
              maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
              plainText
            />
            {errors.description ? (
              <FieldError id="resource-category-description-error">
                {errors.description}
              </FieldError>
            ) : null}
          </div>

          {isEdit ? (
            <div className="flex items-center justify-between gap-4 rounded-lg border border-orange-200/80 bg-orange-50/70 p-4 dark:border-orange-900/70 dark:bg-orange-950/20">
              <div>
                <Label
                  htmlFor="resource-category-status"
                  className="text-sm font-medium"
                >
                  Category status
                </Label>
                <p className="mt-1 text-xs text-muted-foreground">
                  Inactive categories are hidden from resource assignment
                  options.
                </p>
              </div>
              <Switch
                id="resource-category-status"
                checked={isActive}
                onCheckedChange={setIsActive}
                aria-label="Resource category active status"
              />
            </div>
          ) : null}
        </div>

        <FormActions
          changes={changes}
          editing={isEdit}
          pending={saveMutation.isPending}
          saved={saveMutation.isSuccess}
        >
          <div className="flex flex-wrap justify-end gap-3">
            <Button
              variant="outline"
              nativeButton={false}
              render={<Link href="/dashboard/resource-categories" />}
            >
              Cancel
            </Button>
            <Button type="submit" loading={saveMutation.isPending}>
              Add Category
            </Button>
          </div>
        </FormActions>
      </form>
    </main>
  )
}
