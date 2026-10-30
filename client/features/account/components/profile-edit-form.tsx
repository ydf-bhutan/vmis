"use client"

import { useEffect, useId, useState, type FormEvent } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { toast } from "sonner"
import { Save } from "lucide-react"
import { z } from "zod"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { RecordPage } from "@/features/management/components/record-page"
import {
  AlertDialog,
  AlertDialogPortal,
  AlertDialogBackdrop,
  AlertDialogPopup,
  AlertDialogTitle,
  AlertDialogDescription,
} from "@/components/ui/alert-dialog"
import { Choice } from "@/features/locations/components/management-controls"
import { CountrySelect } from "@/features/locations/components/selectors/country-select"
import { LocationCascadeSelect } from "@/features/locations/components/selectors/location-cascade-select"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import { publicCatalog } from "@/features/registration/api/registration-api"
import type { DirectoryItem } from "@/features/registration/types/api"
import { managementError } from "@/features/management/lib/workflow"
import { useRefreshAccount } from "../hooks/use-account"
import { updateMyProfile } from "../api/account-api"
import type { AccountSettings, PersonalProfileInput } from "../types/account"

const schema = z.object({
  username: z
    .string()
    .trim()
    .min(3, "Use at least 3 characters.")
    .max(100)
    .regex(
      /^[A-Za-z0-9_.-]+$/,
      "Use letters, numbers, dots, underscores or hyphens."
    ),
  first_name: z.string().trim().min(1, "First name is required.").max(100),
  middle_name: z.string().trim().max(100),
  last_name: z.string().trim().max(100),
  phone: z
    .string()
    .trim()
    .max(30)
    .refine(
      (value) => !value || /^\+?[\d\s()-]{7,30}$/.test(value),
      "Enter a valid contact number."
    ),
  address_text: z.string().trim().max(2000),
})

function initialValues(data: AccountSettings) {
  const p = data.profile
  return {
    username: data.account.username,
    first_name: p?.first_name ?? data.account.first_name ?? "",
    middle_name: p?.middle_name ?? data.account.middle_name ?? "",
    last_name: p?.last_name ?? data.account.last_name ?? "",
    date_of_birth: p?.date_of_birth ?? "",
    phone: p?.phone ?? "",
    gender: p?.gender ?? "",
    marital_status: p?.marital_status ?? "",
    qualification_id: p?.qualification_id ?? "",
    country_id: p?.country_id ?? "",
    location_id: p?.location_id ?? "",
    address_text: p?.address_text ?? "",
  }
}

export function ProfileEditForm({
  data,
  onClose,
}: {
  data: AccountSettings
  onClose: () => void
}) {
  const prefix = useId()
  const [original] = useState(() => initialValues(data))
  const [draft, setDraft] = useState(original)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [discarding, setDiscarding] = useState(false)
  const refresh = useRefreshAccount()
  const countries = useCountryOptions()
  const qualifications = useQuery({
    queryKey: ["account", "qualifications"],
    queryFn: ({ signal }) =>
      publicCatalog<DirectoryItem>("/public/qualifications", signal),
    staleTime: 60_000,
  })
  const mutation = useMutation({
    mutationFn: updateMyProfile,
    onSuccess: async () => {
      await refresh()
      toast.success("Your profile has been updated.")
      onClose()
    },
  })
  const dirty = JSON.stringify(draft) !== JSON.stringify(original)
  useEffect(() => {
    if (!dirty) return
    const preventDiscard = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = ""
    }
    window.addEventListener("beforeunload", preventDiscard)
    return () => window.removeEventListener("beforeunload", preventDiscard)
  }, [dirty])
  const bhutan =
    countries.data?.find((country) => country.id === draft.country_id)?.iso2 ===
    "BT"
  const change = (field: keyof typeof draft, value: string) =>
    setDraft((current) => ({ ...current, [field]: value }))
  function close() {
    if (!mutation.isPending) {
      if (dirty) setDiscarding(true)
      else onClose()
    }
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (mutation.isPending) return
    const result = schema.safeParse(draft)
    const nextErrors: Record<string, string> = {}
    if (!result.success)
      for (const issue of result.error.issues)
        nextErrors[String(issue.path[0])] = issue.message
    const dateParts = new Intl.DateTimeFormat("en-CA", {
      timeZone: "Asia/Thimphu",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).formatToParts(new Date())
    const datePart = (type: string) =>
      dateParts.find((part) => part.type === type)?.value ?? ""
    const today = `${datePart("year")}-${datePart("month")}-${datePart("day")}`
    if (draft.date_of_birth && draft.date_of_birth >= today)
      nextErrors.date_of_birth = "Date of birth must be in the past."
    if (original.date_of_birth && !draft.date_of_birth)
      nextErrors.date_of_birth = "Date of birth cannot be cleared."
    if (Object.keys(nextErrors).length) {
      setErrors(nextErrors)
      return
    }
    const normalized = { ...draft, ...result.data }
    const input: PersonalProfileInput = {}
    for (const key of Object.keys(draft) as (keyof typeof draft)[]) {
      if (normalized[key] === original[key] && data.profile) continue
      if (key === "date_of_birth" && !normalized[key]) continue
      Object.assign(input, { [key]: normalized[key] || null })
    }
    setErrors({})
    mutation.mutate(input)
  }
  function text(
    field:
      | "username"
      | "first_name"
      | "middle_name"
      | "last_name"
      | "phone"
      | "date_of_birth",
    label: string,
    type = "text",
    required = false
  ) {
    const id = `${prefix}-${field}`
    return (
      <div className="space-y-2">
        <Label htmlFor={id}>
          {label}
          {required && " *"}
        </Label>
        <Input
          id={id}
          type={type}
          value={draft[field]}
          onChange={(event) => change(field, event.target.value)}
          required={required}
          disabled={mutation.isPending}
          maxLength={field === "phone" ? 30 : 100}
          autoComplete={
            field === "username"
              ? "username"
              : field === "first_name"
                ? "given-name"
                : field === "last_name"
                  ? "family-name"
                  : field === "middle_name"
                    ? "additional-name"
                    : field === "phone"
                      ? "tel"
                      : "bday"
          }
          aria-invalid={Boolean(errors[field])}
          aria-describedby={errors[field] ? `${id}-error` : undefined}
        />
        <p id={`${id}-error`} className="text-xs text-destructive">
          {errors[field]}
        </p>
      </div>
    )
  }
  const genderOptions = ["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"].map(
    (value) => ({
      value,
      label:
        value === "PREFER_NOT_TO_SAY"
          ? "Prefer not to say"
          : value.charAt(0) + value.slice(1).toLowerCase(),
    })
  )
  const qualificationOptions = qualifications.data ?? []
  const selectedQualification =
    data.profile?.qualification_id &&
    data.profile.qualification &&
    !qualificationOptions.some(
      (row) => row.id === data.profile?.qualification_id
    )
      ? [
          {
            id: data.profile.qualification_id,
            name: `${data.profile.qualification} (current)`,
          },
          ...qualificationOptions,
        ]
      : qualificationOptions
  return (
    <>
      <RecordPage
        title="Edit profile"
        description="Keep your personal and contact information up to date."
        onClose={close}
        pending={mutation.isPending}
      >
        <form onSubmit={submit} className="space-y-7">
          <section className="space-y-4">
            <h2 className="font-semibold">Personal information</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              {text("username", "Username", "text", true)}
              {text("first_name", "First name", "text", true)}
              {text("middle_name", "Middle name")}
              {text("last_name", "Last name")}
              {text(
                "date_of_birth",
                "Date of birth",
                "date",
                Boolean(original.date_of_birth)
              )}
              <Choice
                label="Gender"
                value={draft.gender || "none"}
                onChange={(value) =>
                  change("gender", value === "none" ? "" : value)
                }
                disabled={mutation.isPending}
                options={[
                  { value: "none", label: "Not specified" },
                  ...genderOptions,
                ]}
              />
              <Choice
                label="Marital status"
                value={draft.marital_status || "none"}
                onChange={(value) =>
                  change("marital_status", value === "none" ? "" : value)
                }
                disabled={mutation.isPending}
                options={[
                  { value: "none", label: "Not specified" },
                  ...[
                    "Single",
                    "Married",
                    "Divorced",
                    "Widowed",
                    "Separated",
                    "Other",
                    "Prefer not to say",
                  ].map((value) => ({ value, label: value })),
                ]}
              />
            </div>
            <Choice
              label="Highest qualification"
              value={draft.qualification_id || "none"}
              onChange={(value) =>
                change("qualification_id", value === "none" ? "" : value)
              }
              disabled={
                mutation.isPending ||
                qualifications.isPending ||
                qualifications.isError
              }
              options={[
                { value: "none", label: "Not specified" },
                ...selectedQualification.map((row) => ({
                  value: row.id,
                  label: row.name,
                })),
              ]}
            />
            {qualifications.isError && (
              <p role="alert" className="text-sm text-destructive">
                Qualifications could not be loaded.{" "}
                <Button
                  type="button"
                  variant="link"
                  onClick={() => void qualifications.refetch()}
                >
                  Retry
                </Button>
              </p>
            )}
          </section>
          <section className="space-y-4 border-t pt-5">
            <h2 className="font-semibold">Contact information</h2>
            {text("phone", "Contact number", "tel")}
            <p className="text-xs text-muted-foreground">
              Your sign-in email is {data.account.email}. Contact an
              administrator to change it.
            </p>
          </section>
          <section className="space-y-4 border-t pt-5">
            <h2 className="font-semibold">Location information</h2>
            <CountrySelect
              value={draft.country_id}
              onValueChange={(id) =>
                setDraft((current) => ({
                  ...current,
                  country_id: id,
                  location_id: "",
                }))
              }
              disabled={mutation.isPending}
            />
            {bhutan && (
              <LocationCascadeSelect
                countryId={draft.country_id}
                value={draft.location_id || null}
                onValueChange={(id) => change("location_id", id ?? "")}
                disabled={mutation.isPending}
              />
            )}
            <div className="space-y-2">
              <Label htmlFor={`${prefix}-address`}>Permanent address</Label>
              <Textarea
                id={`${prefix}-address`}
                value={draft.address_text}
                onChange={(event) => change("address_text", event.target.value)}
                maxLength={2000}
                disabled={mutation.isPending}
                autoComplete="street-address"
              />
            </div>
          </section>
          {mutation.isError && (
            <p role="alert" className="text-sm text-destructive">
              {managementError(mutation.error)}
            </p>
          )}
          <div className="flex justify-end gap-3 border-t pt-5">
            <Button
              type="button"
              variant="outline"
              onClick={close}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={mutation.isPending || (!dirty && Boolean(data.profile))}
            >
              <Save className="size-4" />
              {mutation.isPending ? "Saving…" : "Save changes"}
            </Button>
          </div>
        </form>
      </RecordPage>
      <AlertDialog open={discarding} onOpenChange={setDiscarding}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Discard your changes?</AlertDialogTitle>
            <AlertDialogDescription>
              Your unsaved profile changes will be lost.
            </AlertDialogDescription>
            <div className="flex justify-end gap-3">
              <Button variant="outline" onClick={() => setDiscarding(false)}>
                Keep editing
              </Button>
              <Button variant="destructive" onClick={onClose}>
                Discard changes
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </>
  )
}
