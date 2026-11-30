"use client"

import {
  useEffect,
  useId,
  useState,
  type FormEvent,
  type ReactNode,
} from "react"
import { useMutation } from "@tanstack/react-query"
import { toast } from "sonner"
import { Save, UserRound } from "lucide-react"
import { z } from "zod"
import type { CountryCode } from "libphonenumber-js/max"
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
import { managementError } from "@/features/management/lib/workflow"
import { useRefreshAccount } from "@/features/account/hooks/use-account"
import { PhoneInput } from "@/features/registration/components/phone-input"
import {
  countryForPhone,
  phoneForApi,
  registrationPhoneError,
} from "@/features/registration/lib/phone"

import type { PersonalProfileInput } from "@/features/account/types/account"
import type { PersonalProfile } from "@/features/registration/types/api"
import type { ApiResponse } from "@/lib/api/types"
import type { Portfolio } from "../types"
import { completeProfile, updatePortfolioPersonal } from "../api"

import { ProfileNationalityFields } from "./profile-nationality-fields"

const schema = z.object({
  phone: z.string().trim().max(30),
  address_text: z.string().trim().max(2000),
})

function initialValues(data: Portfolio) {
  const p = data.profile
  return {
    cid: p?.cid ?? "",
    nationality_country_id: p?.nationality_country_id ?? "",
    cid_status: p?.cid_status ?? "",
    date_of_birth: p?.date_of_birth ?? "",
    phone: p?.phone ?? "",
    gender: p?.gender ?? "",
    marital_status: p?.marital_status ?? "",
    country_id: p?.country_id ?? "",
    location_id: p?.location_id ?? "",
    address_text: p?.address_text ?? "",
  }
}

export function PortfolioPersonalForm({
  data,
  onClose,
  complete = false,
  coordinatorApplication = false,
  onSaved,
  progress,
}: {
  data: Portfolio
  onClose: () => void
  complete?: boolean
  coordinatorApplication?: boolean
  onSaved?: () => void
  progress?: ReactNode
}) {
  const prefix = useId()
  const requireContactDetails = complete || coordinatorApplication
  const [original] = useState(() => initialValues(data))
  const [draft, setDraft] = useState(original)
  const [originalNames] = useState(() => ({
    first_name: data.account.first_name ?? data.profile?.first_name ?? "",
    middle_name: data.account.middle_name ?? data.profile?.middle_name ?? "",
    last_name: data.account.last_name ?? data.profile?.last_name ?? "",
  }))
  const [names, setNames] = useState(originalNames)
  const [phoneCountry, setPhoneCountry] = useState<CountryCode>(() =>
    countryForPhone(original.phone)
  )
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [discarding, setDiscarding] = useState(false)
  const refresh = useRefreshAccount()
  const countries = useCountryOptions()
  const mutation = useMutation<
    ApiResponse<Portfolio | PersonalProfile>,
    Error,
    PersonalProfileInput
  >({
    mutationFn: (input: PersonalProfileInput) =>
      complete
        ? completeProfile({
            personal: {
              ...input,
              first_name: names.first_name.trim(),
              middle_name: names.middle_name.trim() || null,
              last_name: names.last_name.trim() || null,
              date_of_birth: draft.date_of_birth,
              gender: draft.gender,
              phone: phoneForApi(draft.phone),
            },
          })
        : updatePortfolioPersonal(input),
    onSuccess: async () => {
      await refresh()
      toast.success(
        complete
          ? "Your personal details have been saved."
          : "Your personal details have been updated."
      )
      if (onSaved) onSaved()
      else onClose()
    },
  })
  const dirty =
    JSON.stringify(draft) !== JSON.stringify(original) ||
    (complete && JSON.stringify(names) !== JSON.stringify(originalNames))
  useEffect(() => {
    if (!dirty) return
    const preventDiscard = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = ""
    }
    window.addEventListener("beforeunload", preventDiscard)
    return () => window.removeEventListener("beforeunload", preventDiscard)
  }, [dirty])
  const selectedCountry =
    countries.data?.find((country) => country.id === draft.country_id) ??
    (data.country?.id === draft.country_id ? data.country : null)
  const bhutan = selectedCountry?.is_bhutan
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
    if (!coordinatorApplication && !draft.nationality_country_id)
      nextErrors.nationality = "Select your nationality."
    if (
      !coordinatorApplication &&
      countries.data?.find((c) => c.id === draft.nationality_country_id)
        ?.is_bhutan
    ) {
      if (!draft.cid_status)
        nextErrors.cidStatus = "Select whether you have a CID."
      if (draft.cid_status === "HAS_CID" && !/^[0-9]{11}$/.test(draft.cid))
        nextErrors.cid = "Enter an 11-digit CID number."
    }
    if (complete) {
      if (!names.first_name.trim())
        nextErrors.first_name = "First name is required."
    }
    if (requireContactDetails) {
      if (!draft.date_of_birth)
        nextErrors.date_of_birth = "Date of birth is required."
      if (!draft.gender) nextErrors.gender = "Select your gender."
      if (!draft.phone.trim()) nextErrors.phone = "Contact number is required."
    }
    if (!result.success)
      for (const issue of result.error.issues)
        nextErrors[String(issue.path[0])] = issue.message
    if (draft.phone.trim()) {
      const error = registrationPhoneError(draft.phone, phoneCountry)
      if (error) nextErrors.phone = error
    }
    if (!coordinatorApplication && draft.cid && !/^[0-9]{11}$/.test(draft.cid))
      nextErrors.cid = "Enter an 11-digit CID number."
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
    const normalized = {
      ...draft,
      ...result.data,
      phone: phoneForApi(draft.phone),
    }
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
    field: "date_of_birth",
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
          autoComplete="bday"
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
  return (
    <>
      <RecordPage
        title={complete ? "Complete your profile" : "Edit personal details"}
        icon={UserRound}
        description={
          complete
            ? "Step 1 of 3: Add your personal details and current address. Fields marked * are required."
            : coordinatorApplication
              ? "Save your personal and contact details to continue your coordinator application."
              : "Keep your personal and contact details up to date."
        }
        onClose={close}
        pending={mutation.isPending}
      >
        {progress}
        <form onSubmit={submit} className="space-y-7">
          <section className="space-y-4">
            <h2 className="font-semibold">Personal information</h2>
            {complete && (
              <div className="grid gap-4 sm:grid-cols-3">
                {(
                  [
                    ["first_name", "First name"],
                    ["middle_name", "Middle name"],
                    ["last_name", "Last name"],
                  ] as const
                ).map(([key, label]) => (
                  <div className="space-y-2" key={key}>
                    <Label htmlFor={`${prefix}-${key}`}>
                      {label}
                      {key === "first_name" ? " *" : ""}
                    </Label>
                    <Input
                      id={`${prefix}-${key}`}
                      value={names[key]}
                      onChange={(event) =>
                        setNames((current) => ({
                          ...current,
                          [key]: event.target.value,
                        }))
                      }
                      required={key === "first_name"}
                      maxLength={100}
                      disabled={mutation.isPending}
                      autoComplete={
                        key === "first_name"
                          ? "given-name"
                          : key === "last_name"
                            ? "family-name"
                            : "additional-name"
                      }
                      aria-invalid={Boolean(errors[key])}
                      aria-describedby={
                        errors[key] ? `${prefix}-${key}-error` : undefined
                      }
                    />
                    {errors[key] && (
                      <p
                        id={`${prefix}-${key}-error`}
                        role="alert"
                        className="text-xs text-destructive"
                      >
                        {errors[key]}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
            <div className="grid gap-4 sm:grid-cols-2">
              {!coordinatorApplication && (
                <ProfileNationalityFields
                  countryId={draft.nationality_country_id}
                  status={draft.cid_status}
                  cid={draft.cid}
                  onChange={(nationality_country_id, cid_status, cid) =>
                    setDraft((current) => ({
                      ...current,
                      nationality_country_id,
                      cid_status,
                      cid,
                    }))
                  }
                  errors={errors}
                  disabled={mutation.isPending}
                  className="grid gap-4"
                />
              )}
              {text(
                "date_of_birth",
                "Date of birth",
                "date",
                requireContactDetails || Boolean(original.date_of_birth)
              )}
              <div className="space-y-2">
                <Choice
                  label="Gender"
                  required={requireContactDetails}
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
                {errors.gender && (
                  <p role="alert" className="text-xs text-destructive">
                    {errors.gender}
                  </p>
                )}
              </div>
              {!coordinatorApplication && (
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
              )}
            </div>
          </section>
          <section className="space-y-4 border-t pt-5">
            <h2 className="font-semibold">Contact information</h2>
            <div className="space-y-2">
              <Label htmlFor={`${prefix}-phone`}>
                Contact number{requireContactDetails ? " *" : ""}
              </Label>
              <PhoneInput
                id={`${prefix}-phone`}
                label="Contact number"
                value={draft.phone}
                required={requireContactDetails}
                onChange={(value) => {
                  change("phone", value)
                  // Clear stale feedback while editing so blur cannot move the
                  // submit button between pointer-down and pointer-up.
                  setErrors((current) => ({ ...current, phone: "" }))
                }}
                country={phoneCountry}
                onCountryChange={setPhoneCountry}
                onBlur={() =>
                  setErrors((current) => ({
                    ...current,
                    phone: draft.phone.trim()
                      ? (registrationPhoneError(draft.phone, phoneCountry) ??
                        "")
                      : "",
                  }))
                }
                maxLength={30}
                disabled={mutation.isPending}
                aria-invalid={Boolean(errors.phone)}
                aria-describedby={`${prefix}-phone-help${errors.phone ? ` ${prefix}-phone-error` : ""}`}
              />
              <p
                id={`${prefix}-phone-help`}
                className="text-xs text-muted-foreground"
              >
                Select the country code, then enter your contact number.
              </p>
              {errors.phone && (
                <p
                  id={`${prefix}-phone-error`}
                  role="alert"
                  className="text-xs text-destructive"
                >
                  {errors.phone}
                </p>
              )}
            </div>
          </section>
          {!coordinatorApplication && (
            <section className="space-y-4 border-t pt-5">
              <h2 className="font-semibold">Current address</h2>
              {bhutan ? (
                <LocationCascadeSelect
                  countryId={draft.country_id}
                  includeCountry
                  layout="grid"
                  onCountryChange={(id) =>
                    setDraft((current) => ({
                      ...current,
                      country_id: id,
                      location_id: "",
                      address_text: "",
                    }))
                  }
                  value={draft.location_id || null}
                  onValueChange={(id) => change("location_id", id ?? "")}
                  disabled={mutation.isPending}
                />
              ) : (
                <CountrySelect
                  value={draft.country_id}
                  onValueChange={(id) =>
                    setDraft((current) => ({
                      ...current,
                      country_id: id,
                      location_id: "",
                      address_text: "",
                    }))
                  }
                  disabled={mutation.isPending}
                />
              )}
              {selectedCountry && !bhutan && (
                <div className="space-y-2">
                  <Label htmlFor={`${prefix}-address`}>
                    Address details (optional)
                  </Label>
                  <Textarea
                    id={`${prefix}-address`}
                    value={draft.address_text}
                    onChange={(event) =>
                      change("address_text", event.target.value)
                    }
                    maxLength={2000}
                    disabled={mutation.isPending}
                    autoComplete="street-address"
                  />
                  <p className="text-xs text-muted-foreground">
                    Add your town, street or postal address where local location
                    choices are unavailable.
                  </p>
                  {errors.address_text && (
                    <p role="alert" className="text-xs text-destructive">
                      {errors.address_text}
                    </p>
                  )}
                </div>
              )}
            </section>
          )}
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
              disabled={
                mutation.isPending ||
                (!complete && !dirty && Boolean(data.profile))
              }
            >
              <Save className="size-4" />
              {mutation.isPending
                ? "Saving…"
                : requireContactDetails
                  ? "Save and continue"
                  : "Save changes"}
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
              Your unsaved profile details will be lost.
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
