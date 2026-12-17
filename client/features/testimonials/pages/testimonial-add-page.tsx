"use client"

import { useState, type ReactNode } from "react"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { MessageSquareQuote, Quote } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { CatalogCharacterCount } from "@/features/catalog-management/components/catalog-character-count"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { addTestimonial } from "../api/testimonials-api"
import { testimonialKeys } from "../hooks/use-testimonials"

const LIST = "/dashboard/testimonials"

type Values = {
  author_name: string
  author_role: string
  title: string
  quote: string
  consent: boolean
}
type Errors = Partial<Record<keyof Values | "form", string>>

const empty: Values = {
  author_name: "",
  author_role: "",
  title: "",
  quote: "",
  consent: false,
}

function FormSection({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: ReactNode
}) {
  return (
    <section className="space-y-4 border-t pt-6 first:border-t-0 first:pt-0">
      <div>
        <h2 className="text-sm font-semibold">{title}</h2>
        {description && (
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        )}
      </div>
      {children}
    </section>
  )
}

function Required() {
  return (
    <span aria-hidden="true" className="ml-1 text-destructive">
      *
    </span>
  )
}

function validate(values: Values): Errors {
  const errors: Errors = {}
  if (!values.author_name.trim())
    errors.author_name = "Enter the author's name."
  if (!values.author_role.trim())
    errors.author_role = "Enter the author's role or affiliation."
  if (!values.title.trim()) errors.title = "Enter a title."
  if (!values.quote.trim()) errors.quote = "Enter the testimonial."
  if (!values.consent)
    errors.consent = "Confirm the author agreed before adding their story."
  return errors
}

/**
 * Staff add stories collected at events, in interviews or from partners. The
 * author has no account here, so the form records their agreement instead.
 */
export function TestimonialAddPage() {
  const router = useRouter()
  const queryClient = useQueryClient()
  const access = usePermissions()
  const canPublish = access.can("testimonials.publish")
  const [values, setValues] = useState(empty)
  const [errors, setErrors] = useState<Errors>({})
  const mutation = useMutation({
    mutationFn: (publish: boolean) =>
      addTestimonial({
        author_name: values.author_name.trim(),
        author_role: values.author_role.trim(),
        title: values.title.trim(),
        quote: values.quote.trim(),
        consent_confirmed: true,
        publish,
      }),
    onSuccess: async (record) => {
      toast.success(
        record.status === "PUBLISHED"
          ? "Testimonial published to the landing page."
          : "Testimonial added for review."
      )
      await queryClient.invalidateQueries({ queryKey: testimonialKeys.all })
      router.push(`${LIST}/${record.id}`)
    },
    onError: (cause) => setErrors({ form: cause.message }),
  })
  const busy = mutation.isPending

  function update<K extends keyof Values>(key: K, value: Values[K]) {
    setValues((current) => ({ ...current, [key]: value }))
    setErrors((current) => {
      if (!current[key] && !current.form) return current
      const next = { ...current }
      delete next[key]
      delete next.form
      return next
    })
  }

  function submit(publish: boolean) {
    if (busy) return
    const found = validate(values)
    setErrors(found)
    if (Object.keys(found).length) {
      const first = Object.keys(found)[0]
      document.getElementById(`testimonial-${first}`)?.focus()
      return
    }
    mutation.mutate(publish)
  }

  function textField(
    key: "author_name" | "author_role" | "title",
    label: string,
    options: {
      maxLength: number
      required?: boolean
      placeholder?: string
      help?: string
    }
  ) {
    const id = `testimonial-${key}`
    const described = [
      options.help ? `${id}-help` : null,
      errors[key] ? `${id}-error` : null,
    ]
      .filter(Boolean)
      .join(" ")
    return (
      <div className="grid gap-2">
        <Label htmlFor={id}>
          {label}
          {options.required ? <Required /> : " (optional)"}
        </Label>
        <Input
          id={id}
          value={values[key]}
          maxLength={options.maxLength}
          placeholder={options.placeholder}
          disabled={busy}
          aria-invalid={Boolean(errors[key])}
          aria-describedby={described || undefined}
          className="bg-card"
          onChange={(event) => update(key, event.target.value)}
        />
        {options.help && (
          <p id={`${id}-help`} className="text-sm text-muted-foreground">
            {options.help}
          </p>
        )}
        {errors[key] && (
          <FieldError id={`${id}-error`}>{errors[key]}</FieldError>
        )}
      </div>
    )
  }

  const previewName = values.author_name.trim() || "Author name"
  const previewRole = values.author_role.trim() || "Role or affiliation"
  const previewQuote =
    values.quote.trim() || "Their words appear here as visitors will read them."

  return (
    <main className="w-full min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        icon={MessageSquareQuote}
        title="Add testimonial"
        description="Add a story you collected at an event, in an interview or from a partner. It appears under the author's name, not yours."
        onClose={() => router.push(LIST)}
        pending={busy}
      >
        <form
          noValidate
          className="space-y-6"
          onSubmit={(event) => {
            event.preventDefault()
            submit(canPublish)
          }}
        >
          <FormSection
            title="Author"
            description="Shown with the testimonial on the landing page."
          >
            <div className="grid gap-5 md:grid-cols-2">
              {textField("author_name", "Name", {
                maxLength: 120,
                required: true,
                placeholder: "e.g. Karma Wangmo",
              })}
              {textField("author_role", "Role or affiliation", {
                maxLength: 120,
                required: true,
                placeholder: "e.g. Volunteer, Paro",
              })}
            </div>
          </FormSection>

          <FormSection title="Testimonial">
            {textField("title", "Title", {
              maxLength: 200,
              required: true,
              help: "For your team's review list. Visitors don't see it.",
            })}
            <div className="grid gap-2">
              <Label htmlFor="testimonial-quote">
                Testimonial
                <Required />
              </Label>
              <Textarea
                id="testimonial-quote"
                value={values.quote}
                maxLength={10000}
                rows={6}
                disabled={busy}
                placeholder="Write their words as they shared them…"
                aria-invalid={Boolean(errors.quote)}
                aria-describedby={
                  errors.quote ? "testimonial-quote-error" : undefined
                }
                className="resize-y bg-card"
                onChange={(event) => update("quote", event.target.value)}
              />
              <CatalogCharacterCount value={values.quote} maxLength={10000} />
              {errors.quote && (
                <FieldError id="testimonial-quote-error">
                  {errors.quote}
                </FieldError>
              )}
            </div>
          </FormSection>

          <FormSection
            title="Preview"
            description="How the testimonial appears on the landing page."
          >
            <figure
              aria-label="Landing page preview"
              className="rounded-xl border bg-card p-5 sm:p-6"
            >
              <Quote
                aria-hidden="true"
                className="size-5 text-muted-foreground"
              />
              <blockquote
                className={`mt-3 line-clamp-6 text-sm leading-6 whitespace-pre-line ${values.quote.trim() ? "" : "text-muted-foreground"}`}
              >
                {previewQuote}
              </blockquote>
              <figcaption className="mt-4 border-t pt-4">
                <p className="text-sm font-medium [overflow-wrap:anywhere]">
                  {previewName}
                </p>
                <p className="text-sm [overflow-wrap:anywhere] text-muted-foreground">
                  {previewRole}
                </p>
              </figcaption>
            </figure>
          </FormSection>

          <FormSection title="Consent">
            <div className="grid gap-2">
              <Label
                htmlFor="testimonial-consent"
                className="items-start gap-3 rounded-lg border bg-card p-4 font-normal"
              >
                <Checkbox
                  id="testimonial-consent"
                  checked={values.consent}
                  disabled={busy}
                  aria-invalid={Boolean(errors.consent)}
                  aria-describedby={
                    errors.consent ? "testimonial-consent-error" : undefined
                  }
                  onCheckedChange={(next) => update("consent", next === true)}
                  className="mt-0.5"
                />
                <span className="grid gap-1">
                  <span className="font-medium">
                    The author agreed to share this publicly
                  </span>
                  <span className="text-muted-foreground">
                    They agreed to their words, name and role appearing on the
                    public landing page. Your confirmation is recorded with the
                    testimonial.
                  </span>
                </span>
              </Label>
              {errors.consent && (
                <FieldError id="testimonial-consent-error">
                  {errors.consent}
                </FieldError>
              )}
            </div>
          </FormSection>

          <div className="flex flex-wrap justify-end gap-3 border-t pt-6">
            {errors.form && (
              <p className="w-full text-sm text-destructive" role="alert">
                {errors.form}
              </p>
            )}
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => router.push(LIST)}
            >
              Cancel
            </Button>
            {canPublish && (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => submit(false)}
              >
                Save for review
              </Button>
            )}
            <Button type="submit" disabled={busy}>
              {busy
                ? "Saving…"
                : canPublish
                  ? "Publish testimonial"
                  : "Add for review"}
            </Button>
          </div>
        </form>
      </CatalogEditorSection>
    </main>
  )
}
