"use client"

import { PageTitle } from "@/components/page-title"
import {
  CATALOG_NAME_MAX_LENGTH,
  CATALOG_DESCRIPTION_MAX_LENGTH,
} from "@/features/catalog-management/lib/catalog-limits"
import { CatalogCharacterCount } from "@/features/catalog-management/components/catalog-character-count"

import { useRef, useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Trophy } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { confirmLeave } from "@/lib/leave-guard"
import { FieldDescription, FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { Choice } from "@/features/locations/components/management-controls"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { uploadBadgeArtwork } from "../api/artwork-upload"
import { saveBadgeRule } from "../api/badges-api"
import { ArtworkInput } from "../components/artwork-input"
import { badgeKeys, useBadgeOptions, useBadgeRule } from "../hooks/use-badges"
import type {
  AwardMethod,
  BadgeOptions,
  BadgeRule,
  BadgeRuleInput,
  Measurement,
  Recipient,
} from "../types/badge-rule"

export function bhutanDateInput(value: string) {
  return new Date(new Date(value).getTime() + 6 * 3600000)
    .toISOString()
    .slice(0, 16)
}
export function bhutanDateIso(value: string) {
  const date = new Date(`${value}+06:00`)
  return value && Number.isFinite(date.getTime()) ? date.toISOString() : ""
}

const schema = z
  .object({
    name: z
      .string()
      .trim()
      .min(1, "Badge or milestone name is required.")
      .max(CATALOG_NAME_MAX_LENGTH, "Name must be 255 characters or fewer."),
    description: z
      .string()
      .trim()
      .max(
        CATALOG_DESCRIPTION_MAX_LENGTH,
        "Description must be 10,000 characters or fewer."
      ),
    eligible_user_type: z.enum(["VOLUNTEER", "COORDINATOR", "BOTH"]),
    measurement_type: z.enum([
      "VERIFIED_VOLUNTEER_HOURS",
      "COORDINATOR_SERVICE_YEARS",
      "VERIFIED_ACHIEVEMENT",
    ]),
    award_method: z.enum(["AUTOMATIC", "MANUAL"]),
    threshold: z.string(),
    effective_at: z.iso.datetime({
      offset: true,
      error: "Choose a valid effective date.",
    }),
    expires_at: z.union([z.iso.datetime({ offset: true }), z.literal("")]),
  })
  .superRefine((values, ctx) => {
    const add = (path: string, message: string) =>
      ctx.addIssue({ code: "custom", path: [path], message })
    if (
      values.measurement_type !== "VERIFIED_ACHIEVEMENT" &&
      (!/^\d{1,10}(?:\.\d{1,2})?$/.test(values.threshold) ||
        Number(values.threshold) <= 0)
    )
      add(
        "threshold",
        "Enter a positive threshold with up to two decimal places."
      )
    if (
      values.measurement_type === "VERIFIED_ACHIEVEMENT" &&
      values.award_method !== "MANUAL"
    )
      add("award_method", "Verified achievements use manual awards.")
    if (
      values.measurement_type === "COORDINATOR_SERVICE_YEARS" &&
      values.eligible_user_type === "VOLUNTEER"
    )
      add(
        "eligible_user_type",
        "Coordinator service rules must include coordinators."
      )
    if (values.expires_at && values.expires_at <= values.effective_at)
      add("expires_at", "Expiry must be after the effective date.")
  })

function Form({
  record,
  options,
}: {
  record?: BadgeRule
  options: BadgeOptions
}) {
  const router = useRouter(),
    access = usePermissions(),
    queryClient = useQueryClient()
  const [name, setName] = useState(record?.name ?? "")
  const [description, setDescription] = useState(record?.description ?? "")
  const [recipient, setRecipient] = useState<Recipient>(
    record?.eligible_user_type ?? "BOTH"
  )
  const [measurement, setMeasurement] = useState<Measurement>(
    record?.measurement_type ?? "VERIFIED_VOLUNTEER_HOURS"
  )
  const [threshold, setThreshold] = useState(record?.threshold_value ?? "")
  const [method, setMethod] = useState<AwardMethod>(
    record?.award_method ?? "AUTOMATIC"
  )
  const [awardCertificate, setAwardCertificate] = useState(
    record?.award_certificate_when_earned ?? false
  )
  const [effective, setEffective] = useState(() =>
    bhutanDateInput(record?.effective_at ?? new Date().toISOString())
  )
  const [expires, setExpires] = useState(
    record?.expires_at ? bhutanDateInput(record.expires_at) : ""
  )
  const [active, setActive] = useState(record?.is_active ?? true)
  const [statusEdited, setStatusEdited] = useState(false)
  const [fileId, setFileId] = useState(record?.badge_file_id ?? null)
  const [selected, setSelected] = useState<File | null>(null)
  const uploaded = useRef<{ file: File; id: string } | null>(null)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const changes = useFormChanges(
    {
      name,
      description,
      recipient,
      measurement,
      threshold,
      method,
      awardCertificate,
      effective,
      expires,
      active,
      fileId,
      selected,
    },
    (values) => {
      setName(values.name)
      setDescription(values.description)
      setRecipient(values.recipient)
      setMeasurement(values.measurement)
      setThreshold(values.threshold)
      setMethod(values.method)
      setAwardCertificate(values.awardCertificate)
      setEffective(values.effective)
      setExpires(values.expires)
      setActive(values.active)
      setFileId(values.fileId)
      setSelected(values.selected)
      setErrors({})
    }
  )
  const canStatus = access.can("badge_rules.deactivate")
  const mutation = useMutation({
    mutationFn: async (values: z.infer<typeof schema>) => {
      let badgeId = fileId
      if (selected) {
        if (uploaded.current?.file !== selected)
          uploaded.current = {
            file: selected,
            id: await uploadBadgeArtwork(
              selected,
              options.artwork.max_size_bytes
            ),
          }
        badgeId = uploaded.current.id
      }
      const input: BadgeRuleInput = {
        name: values.name,
        description: values.description || null,
        badge_file_id: badgeId,
        eligible_user_type: values.eligible_user_type,
        measurement_type: values.measurement_type,
        award_method: values.award_method,
        award_certificate_when_earned: awardCertificate,
        threshold_value:
          values.measurement_type === "VERIFIED_ACHIEVEMENT"
            ? null
            : values.threshold,
        effective_at: values.effective_at,
        expires_at: values.expires_at || null,
        display_order: record?.display_order ?? 0,
        ...(record && canStatus && statusEdited && active !== record.is_active
          ? { is_active: active }
          : {}),
      }
      return saveBadgeRule(input, record?.id)
    },
    onSuccess: async () => {
      toast.success(`Badge rule ${record ? "updated" : "created"}.`)
      await queryClient.invalidateQueries({ queryKey: badgeKeys.all })
      router.push("/dashboard/badge-rules")
    },
    onError: (error) => toast.error(error.message),
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (mutation.isPending) return
    const result = schema.safeParse({
      name,
      description,
      eligible_user_type: effectiveRecipient,
      measurement_type: measurement,
      threshold: threshold.trim(),
      award_method: method,
      effective_at: bhutanDateIso(effective),
      expires_at: expires ? bhutanDateIso(expires) : "",
    })
    if (!result.success) {
      const next: Record<string, string> = {}
      for (const issue of result.error.issues)
        next[String(issue.path[0])] ??= issue.message
      setErrors(next)
      return
    }
    setErrors({})
    mutation.mutate(result.data)
  }
  function changeMeasurement(value: string) {
    const next = value as Measurement
    setMeasurement(next)
    if (next === "VERIFIED_ACHIEVEMENT") {
      setThreshold("")
      setMethod("MANUAL")
    }
    if (next === "COORDINATOR_SERVICE_YEARS" && recipient === "VOLUNTEER")
      setRecipient("COORDINATOR")
  }
  // Verified service hours include coordinator contributions, so hour badges
  // are open to volunteers and coordinators alike.
  const hoursRule = measurement === "VERIFIED_VOLUNTEER_HOURS"
  const effectiveRecipient: Recipient = hoursRule ? "BOTH" : recipient
  const error = (key: string) =>
    errors[key] && (
      <FieldError id={`badge-${key}-error`}>{errors[key]}</FieldError>
    )
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href="/dashboard/badge-rules" />}
      >
        <ArrowLeft className="size-4" />
        Back
      </Button>
      <PageTitle icon={Trophy} className="mt-6">
        {record ? "Edit" : "Add"} Badge and Milestone Rule
      </PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        {record
          ? "Update the eligibility, timing and availability of this rule."
          : "Define the badge, eligibility and timing. New rules are Active by default."}
      </p>
      <form onSubmit={submit} noValidate className="mt-7 space-y-6">
        <div className="space-y-2">
          <Label htmlFor="badge-name">Badge or Milestone Name *</Label>
          <Input
            id="badge-name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={CATALOG_NAME_MAX_LENGTH}
            disabled={mutation.isPending}
            required
            aria-invalid={Boolean(errors.name)}
            aria-describedby={errors.name ? "badge-name-error" : undefined}
            placeholder="Name"
            className="bg-card"
          />
          <CatalogCharacterCount
            value={name}
            maxLength={CATALOG_NAME_MAX_LENGTH}
          />
          {error("name")}
        </div>
        <div className="space-y-2">
          <Label htmlFor="badge-description">
            Badge or Milestone Description
          </Label>
          <Textarea
            id="badge-description"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
            disabled={mutation.isPending}
            aria-invalid={Boolean(errors.description)}
            aria-describedby={
              errors.description ? "badge-description-error" : undefined
            }
            rows={5}
            className="bg-card"
            placeholder="Describe this badge or milestone (optional)"
          />
          <CatalogCharacterCount
            value={description}
            maxLength={CATALOG_DESCRIPTION_MAX_LENGTH}
            plainText
          />
          {error("description")}
        </div>
        <ArtworkInput
          ruleId={record?.id}
          fileId={fileId}
          selected={selected}
          maxBytes={options.artwork.max_size_bytes}
          disabled={mutation.isPending}
          canUpload={access.can(["files.upload", "files.view_own"])}
          onSelect={(file) => {
            setSelected(file)
            uploaded.current = null
          }}
          onRemove={() => {
            setSelected(null)
            setFileId(null)
            uploaded.current = null
          }}
        />
        <div className="grid min-w-0 grid-cols-1 gap-6 sm:grid-cols-2">
          <div>
            <Choice
              id="badge-recipient"
              label="Eligible User Type"
              value={effectiveRecipient}
              onChange={(value) => setRecipient(value as Recipient)}
              options={options.eligible_user_types}
              disabled={mutation.isPending || hoursRule}
              required
            />
            {hoursRule && (
              <FieldDescription className="mt-2">
                Verified service hours include volunteer and coordinator hours,
                so this badge is open to both.
              </FieldDescription>
            )}
            {error("eligible_user_type")}
          </div>
          <div>
            <Choice
              id="badge-measurement"
              label="Measurement Type"
              value={measurement}
              onChange={changeMeasurement}
              options={options.measurement_types}
              disabled={mutation.isPending}
              required
            />
            {error("measurement_type")}
          </div>
          <div className="space-y-2">
            <Label htmlFor="badge-threshold">
              Required Threshold
              {measurement === "VERIFIED_ACHIEVEMENT" ? "" : " *"}
            </Label>
            <Input
              id="badge-threshold"
              type="number"
              min="0.01"
              max="9999999999.99"
              step="0.01"
              value={threshold}
              onChange={(e) => setThreshold(e.target.value)}
              disabled={
                mutation.isPending || measurement === "VERIFIED_ACHIEVEMENT"
              }
              aria-invalid={Boolean(errors.threshold)}
              aria-describedby="badge-threshold-help"
              placeholder={
                measurement === "VERIFIED_ACHIEVEMENT"
                  ? "Not required"
                  : "e.g. 100"
              }
              className="bg-card"
            />
            <div id="badge-threshold-help">
              {error("threshold")}
              <p className="text-xs text-muted-foreground">
                {measurement === "VERIFIED_ACHIEVEMENT"
                  ? "Awarded after an achievement is reviewed."
                  : measurement === "COORDINATOR_SERVICE_YEARS"
                    ? "Years of coordinator service."
                    : "Verified volunteer and coordinator hours combined."}
              </p>
            </div>
          </div>
          <div>
            <Choice
              id="badge-award"
              label="Award Method"
              value={method}
              onChange={(value) => setMethod(value as AwardMethod)}
              options={options.award_methods.filter(
                (option) =>
                  measurement !== "VERIFIED_ACHIEVEMENT" ||
                  option.value === "MANUAL"
              )}
              disabled={mutation.isPending}
              required
            />
            {error("award_method")}
            <div className="mt-4 flex items-start gap-3">
              <Switch
                id="badge-award-certificate"
                checked={awardCertificate}
                onCheckedChange={setAwardCertificate}
                disabled={mutation.isPending}
                aria-describedby="badge-award-certificate-help"
              />
              <div className="space-y-1">
                <Label htmlFor="badge-award-certificate">
                  Award a certificate when earned
                </Label>
                <p
                  id="badge-award-certificate-help"
                  className="text-xs text-muted-foreground"
                >
                  Applies to newly earned volunteer badges.
                </p>
              </div>
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="badge-effective">
              Effective Date (Bhutan time) *
            </Label>
            <Input
              id="badge-effective"
              type="datetime-local"
              value={effective}
              onChange={(e) => setEffective(e.target.value)}
              disabled={mutation.isPending}
              required
              aria-invalid={Boolean(errors.effective_at)}
              aria-describedby={
                errors.effective_at
                  ? "badge-effective_at-error badge-effective-help"
                  : "badge-effective-help"
              }
              className="min-w-0 bg-card"
            />
            {error("effective_at")}
            <p
              id="badge-effective-help"
              className="text-xs text-muted-foreground"
            >
              Set a future date to prepare a rule ahead of time.
            </p>
          </div>
          {record && (
            <div>
              <Choice
                id="badge-status"
                label="Status"
                value={
                  (statusEdited ? active : record.is_active)
                    ? "active"
                    : "inactive"
                }
                onChange={(value) => {
                  setActive(value === "active")
                  setStatusEdited(true)
                }}
                options={[
                  { value: "active", label: "Active" },
                  { value: "inactive", label: "Inactive" },
                ]}
                disabled={mutation.isPending || !canStatus}
              />
              <p className="mt-2 text-xs text-muted-foreground">
                Inactive pauses this rule without deleting it.
              </p>
            </div>
          )}
          <div className={record ? "space-y-2 sm:col-span-2" : "space-y-2"}>
            <Label htmlFor="badge-expires">
              Expiry Date (optional, Bhutan time)
            </Label>
            <Input
              id="badge-expires"
              type="datetime-local"
              value={expires}
              onChange={(e) => setExpires(e.target.value)}
              disabled={mutation.isPending}
              aria-invalid={Boolean(errors.expires_at)}
              aria-describedby={
                errors.expires_at ? "badge-expires_at-error" : undefined
              }
              className="min-w-0 bg-card"
            />
            {error("expires_at")}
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
                confirmLeave(() => router.push("/dashboard/badge-rules"))
              }
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Saving…" : "Add Rule"}
            </Button>
          </div>
        </FormActions>
      </form>
    </main>
  )
}

function Content({ ruleId }: { ruleId?: string }) {
  const options = useBadgeOptions(),
    rule = useBadgeRule(ruleId)
  if (options.isPending || (ruleId && rule.isPending))
    return (
      <main
        role="status"
        aria-label="Loading badge rule"
        className="mx-auto max-w-[900px] space-y-5 p-5"
      >
        <Skeleton className="h-9 w-24" />
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-36 w-full" />
        <Skeleton className="h-36 w-full" />
      </main>
    )
  if (options.isError || (ruleId && rule.isError))
    return (
      <main className="mx-auto max-w-[900px] p-5">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/badge-rules" />}
        >
          Back
        </Button>
        <div role="alert" className="mt-5 rounded-lg border bg-card p-5">
          <PageTitle>Badge rule unavailable</PageTitle>
          <p className="mt-2 text-sm">
            {options.error?.message ?? rule.error?.message}
          </p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => {
              void options.refetch()
              if (ruleId) void rule.refetch()
            }}
          >
            Retry
          </Button>
        </div>
      </main>
    )
  return (
    <Form
      key={ruleId ?? "new"}
      record={ruleId ? rule.data : undefined}
      options={options.data!}
    />
  )
}
export function BadgeRuleFormPage({ ruleId }: { ruleId?: string }) {
  return (
    <PermissionGate
      permissions={
        ruleId
          ? ["badge_rules.read", "badge_rules.update"]
          : "badge_rules.create"
      }
    >
      <Content key={ruleId ?? "new"} ruleId={ruleId} />
    </PermissionGate>
  )
}
