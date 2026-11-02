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
import { ArrowLeft, CalendarClock } from "lucide-react"

import { Button } from "@/components/ui/button"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { volunteerTermKeys } from "@/features/volunteer-terms/api/query-keys"
import {
  createVolunteerTerm,
  updateVolunteerTerm,
  updateVolunteerTermStatus,
} from "@/features/volunteer-terms/api/volunteer-terms-api"
import { useVolunteerTerm } from "@/features/volunteer-terms/hooks/use-volunteer-terms"

const termSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, "Volunteer term name is required.")
    .max(CATALOG_NAME_MAX_LENGTH, "Name must be 255 characters or fewer."),
  description: z
    .string()
    .trim()
    .max(
      CATALOG_DESCRIPTION_MAX_LENGTH,
      "Description must be 10,000 characters or fewer."
    ),
  duration: z
    .number()
    .int("Duration must be a whole number of years.")
    .min(1, "Duration must be at least 1 year.")
    .max(100, "Duration cannot exceed 100 years."),
})

type Props = { termId?: string }
type FormErrors = { name?: string; description?: string; duration?: string }

export function VolunteerTermFormPage({ termId }: Props) {
  const isEdit = Boolean(termId)
  const router = useRouter()
  const queryClient = useQueryClient()
  const termQuery = useVolunteerTerm(termId ?? "")
  const [hydratedTerm, setHydratedTerm] = useState<string | null>(null)
  const [name, setName] = useState("")
  const [description, setDescription] = useState("")
  const [duration, setDuration] = useState("1")
  const [isActive, setIsActive] = useState(true)
  const [errors, setErrors] = useState<FormErrors>({})

  if (termQuery.data && hydratedTerm !== termQuery.data.id) {
    const term = termQuery.data
    setName(term.name)
    setDescription(term.description ?? "")
    setDuration(String(term.duration_years))
    setIsActive(term.is_active)
    setHydratedTerm(term.id)
  }

  const saveMutation = useMutation({
    mutationFn: async (values: {
      name: string
      description: string | null
      duration: number
      isActive: boolean
    }) => {
      const input = {
        name: values.name,
        description: values.description,
        duration_years: values.duration,
      }
      if (!termId) return createVolunteerTerm(input)
      const saved = await updateVolunteerTerm(termId, input)
      if (saved.is_active !== values.isActive) {
        return updateVolunteerTermStatus(termId, values.isActive)
      }
      return saved
    },
    onSuccess: async () => {
      toast.success(
        isEdit ? "Volunteer term updated." : "Volunteer term created."
      )
      await queryClient.invalidateQueries({ queryKey: volunteerTermKeys.all })
      await queryClient.invalidateQueries({
        queryKey: ["registration", "directory"],
      })
      router.push("/dashboard/volunteer-terms")
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not save the volunteer term."
      ),
  })

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const result = termSchema.safeParse({
      name,
      description,
      duration: Number(duration),
    })
    if (!result.success) {
      const nextErrors: FormErrors = {}
      for (const issue of result.error.issues) {
        const field = issue.path[0] as keyof FormErrors
        nextErrors[field] ??= issue.message
      }
      setErrors(nextErrors)
      return
    }

    setErrors({})
    saveMutation.mutate({
      name: result.data.name,
      description: result.data.description || null,
      duration: result.data.duration,
      isActive,
    })
  }

  if (
    isEdit &&
    (termQuery.isPending || (termQuery.data && hydratedTerm !== termId))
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

  if (isEdit && (termQuery.isError || !termQuery.data)) {
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/volunteer-terms" />}
        >
          <ArrowLeft data-icon="inline-start" /> Back to volunteer terms
        </Button>
        <div
          role="alert"
          className="mt-6 rounded-lg border border-border bg-card p-5"
        >
          <PageTitle>Volunteer term unavailable</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            This term could not be loaded.
          </p>
          {termQuery.isError ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => void termQuery.refetch()}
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
        render={<Link href="/dashboard/volunteer-terms" />}
      >
        <ArrowLeft data-icon="inline-start" /> Back
      </Button>

      <div className="mt-6 mb-6">
        <PageTitle icon={CalendarClock}>
          {" "}
          {isEdit ? "Edit Volunteer Term" : "Add Volunteer Term"}
        </PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage approved volunteer terms and membership validity periods used
          in volunteer records.
        </p>
      </div>

      <form onSubmit={handleSubmit} noValidate>
        <div className="space-y-6">
          <div className="space-y-2">
            <Label htmlFor="volunteer-term-name">
              Volunteer Term Name <span aria-hidden="true">*</span>
            </Label>
            <Input
              id="volunteer-term-name"
              value={name}
              onChange={(event) => {
                setName(event.target.value)
                setErrors((current) => ({ ...current, name: undefined }))
              }}
              placeholder="e.g. One-Year Volunteer Term"
              aria-invalid={Boolean(errors.name)}
              aria-describedby={
                errors.name ? "volunteer-term-name-error" : undefined
              }
              maxLength={CATALOG_NAME_MAX_LENGTH}
              autoComplete="off"
              className="bg-card"
            />
            <CatalogCharacterCount
              value={name}
              maxLength={CATALOG_NAME_MAX_LENGTH}
            />
            {errors.name ? (
              <FieldError id="volunteer-term-name-error">
                {errors.name}
              </FieldError>
            ) : null}
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between gap-3">
              <Label htmlFor="volunteer-term-description">
                Volunteer Term Description{" "}
                <span className="font-normal text-muted-foreground">
                  (optional)
                </span>
              </Label>
            </div>
            <Textarea
              id="volunteer-term-description"
              value={description}
              onChange={(event) => {
                setDescription(event.target.value)
                setErrors((current) => ({ ...current, description: undefined }))
              }}
              placeholder="Describe the membership validity period and who it applies to."
              rows={6}
              maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
              aria-invalid={Boolean(errors.description)}
              aria-describedby={
                errors.description
                  ? "volunteer-term-description-error"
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
              <FieldError id="volunteer-term-description-error">
                {errors.description}
              </FieldError>
            ) : null}
          </div>

          <div className="space-y-2">
            <Label htmlFor="volunteer-term-duration">
              Duration (years) <span aria-hidden="true">*</span>
            </Label>
            <Input
              id="volunteer-term-duration"
              type="number"
              inputMode="numeric"
              min={1}
              max={100}
              step={1}
              value={duration}
              onChange={(event) => {
                setDuration(event.target.value)
                setErrors((current) => ({ ...current, duration: undefined }))
              }}
              placeholder="Enter duration in years"
              aria-invalid={Boolean(errors.duration)}
              aria-describedby={
                errors.duration ? "volunteer-term-duration-error" : undefined
              }
              className="bg-card"
            />
            {errors.duration ? (
              <FieldError id="volunteer-term-duration-error">
                {errors.duration}
              </FieldError>
            ) : null}
            <p className="text-xs text-muted-foreground">
              Enter a whole number from 1 to 50 years.
            </p>
          </div>

          {isEdit ? (
            <div className="flex items-center justify-between gap-4 rounded-lg border border-orange-200/80 bg-orange-50/70 p-4 dark:border-orange-900/70 dark:bg-orange-950/20">
              <div>
                <Label
                  htmlFor="volunteer-term-status"
                  className="text-sm font-medium"
                >
                  Term status
                </Label>
                <p className="mt-1 text-xs text-muted-foreground">
                  Inactive terms are unavailable when assigning a volunteer
                  term.
                </p>
              </div>
              <Switch
                id="volunteer-term-status"
                checked={isActive}
                onCheckedChange={setIsActive}
                aria-label="Volunteer term active status"
              />
            </div>
          ) : null}
        </div>

        <div className="mt-5 flex flex-wrap justify-end gap-3">
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/dashboard/volunteer-terms" />}
          >
            Cancel
          </Button>
          <Button type="submit" loading={saveMutation.isPending}>
            {isEdit ? "Apply Changes" : "Add Volunteer Term"}
          </Button>
        </div>
      </form>
    </main>
  )
}
