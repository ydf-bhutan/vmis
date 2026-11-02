"use client"

import { apiFieldErrors, focusFormError } from "@/lib/api/form-errors"
import { organizationDraftErrorAliases } from "@/features/organizations/types/details"
import { organizationCertificateErrors } from "@/features/organizations/schemas/organization-details-schema"

import { organizationDetailsDraft } from "@/features/organizations/types/details"
import { useEffect, useRef, useState, type FormEvent } from "react"
import Link from "next/link"
import { ArrowLeft, ArrowRight, Info } from "lucide-react"
import { Alert, AlertTitle, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { FieldGroup } from "@/components/ui/field"
import { useQueryClient } from "@tanstack/react-query"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { accountDraft } from "../lib/account-draft"
import { validatePersonal } from "../lib/validation"
import type { Portfolio } from "@/features/portfolios/types"
import { ConsentUpload } from "@/features/registration/components/consent-upload"
import { ApplicationProgress } from "@/features/registration/components/application-progress"
import { CoordinatorScope } from "@/features/registration/components/coordinator-scope"
import { RegistrationField } from "@/features/registration/components/registration-field"
import {
  genders,
  initialDraft,
  maritalStatuses,
  steps,
} from "@/features/registration/data/registration-options"
import {
  consentRequired,
  todayDate,
  validateStep,
} from "@/features/registration/lib/validation"
import {
  organizationPayload,
  personalPayload,
} from "@/features/registration/lib/payloads"
import {
  submitMembership,
  submitOrganization,
} from "@/features/registration/lib/submission"
import {
  registrationRequest,
  ownRecords,
  uploadDocument,
} from "@/features/registration/api/registration-api"
import { useRegistrationAccount } from "@/features/registration/hooks/use-registration-account"
import { useRegistrationDirectory } from "@/features/registration/hooks/use-registration-directory"
import { RegistrationLocationFields } from "./registration-location-fields"
import { changeLocation } from "../lib/location-draft"
import { ApiError } from "@/lib/api/http"
import {
  countryForPhone,
  phoneForApi,
  phoneCountryField,
} from "@/features/registration/lib/phone"
import type {
  RegistrationDraft,
  RegistrationErrors,
} from "@/features/registration/types/registration"
import type {
  Consent,
  Membership,
  OnboardingStatus,
  OrganizationRequest,
} from "@/features/registration/types/api"

export function VolunteerRegistrationForm() {
  const queryClient = useQueryClient()
  const [step, setStep] = useState(0)
  const [restoring, setRestoring] = useState(true)
  const [restoreAttempt, setRestoreAttempt] = useState(0)
  const [restored, setRestored] = useState(false)
  const [savedDetails, setSavedDetails] = useState<Portfolio | null>(null)
  const [initialStatus, setInitialStatus] = useState<OnboardingStatus | null>(
    null
  )
  const [draft, setDraft] = useState<RegistrationDraft>(initialDraft)
  const [consent, setConsent] = useState<File | null>(null)
  const [organizationDocument, setOrganizationDocument] = useState<File | null>(
    null
  )
  const [requestOrganization, setRequestOrganization] = useState(false)
  const [independent, setIndependent] = useState(false)
  const [errors, setErrors] = useState<RegistrationErrors>({})
  const [review, setReview] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [existingConsent, setExistingConsent] = useState<Consent | null>(null)
  const [result, setResult] = useState<{
    membership: Membership | null
    consent: Consent | null
    organization: OrganizationRequest | null
    status: OnboardingStatus
  } | null>(null)
  const requestCheckpoint = useRef<{
    key: string
    record: OrganizationRequest
  } | null>(null)
  const consentCheckpoint = useRef<Consent | null>(null)
  const pending = useRef(false)
  const headingRef = useRef<HTMLHeadingElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const shouldFocus = useRef(false)
  const directory = useRegistrationDirectory()
  const session = useRegistrationAccount()
  const restore = session.restore
  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const active = await restore()
        const status = await registrationRequest<OnboardingStatus>(
          "/me/onboarding-status"
        )
        const pendingOrganization = (
          await ownRecords<OrganizationRequest>(
            "/me/organization-registration-requests"
          )
        ).find(
          (record) =>
            !active.details.membership &&
            record.status === "PENDING" &&
            !record.approved_organization_id &&
            record.country_id === active.details.country?.id &&
            record.location_id === active.details.profile?.location_id
        )
        let currentConsent: Consent | null = null
        try {
          currentConsent = await registrationRequest<Consent>(
            "/me/volunteer-consent"
          )
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== 404) throw error
        }
        if (cancelled) return
        setDraft((current) => ({
          ...current,
          ...accountDraft(active.details),
          ...(pendingOrganization
            ? {
                organizationName: pendingOrganization.organization_name,
                organizationType: pendingOrganization.organization_type_id,
                ...organizationDetailsDraft(pendingOrganization),
                organizationLogoFileId: pendingOrganization.logo_file_id ?? "",
                organizationEmail: pendingOrganization.email ?? "",
                organizationPhone: pendingOrganization.phone ?? "",
                organizationPhoneCountry: countryForPhone(
                  pendingOrganization.phone ?? ""
                ),
                referenceNumber: pendingOrganization.registration_number ?? "",
              }
            : {}),
          ...(currentConsent?.status === "REVISION_REQUIRED"
            ? {
                guardianName: currentConsent.guardian_name ?? "",
                guardianRelationship:
                  currentConsent.guardian_relationship ?? "",
                guardianPhone: currentConsent.guardian_phone ?? "",
                guardianPhoneCountry: countryForPhone(
                  currentConsent.guardian_phone ?? ""
                ),
                guardianEmail: currentConsent.guardian_email ?? "",
              }
            : {}),
        }))
        setSavedDetails(active.details)
        setInitialStatus(status)
        const independentSaved = Boolean(
          active.details.country &&
          !active.details.membership &&
          !pendingOrganization &&
          !status.volunteer.blocking_reasons.includes(
            "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE"
          )
        )
        setIndependent(independentSaved)
        if (pendingOrganization) {
          setRequestOrganization(true)
          const restoredDraft = {
            ...initialDraft,
            ...accountDraft(active.details),
            organizationName: pendingOrganization.organization_name,
            organizationType: pendingOrganization.organization_type_id,
            ...organizationDetailsDraft(pendingOrganization),
            organizationLogoFileId: pendingOrganization.logo_file_id ?? "",
            organizationEmail: pendingOrganization.email ?? "",
            organizationPhone: pendingOrganization.phone ?? "",
            referenceNumber: pendingOrganization.registration_number ?? "",
          }
          requestCheckpoint.current = {
            record: pendingOrganization,
            key: JSON.stringify(
              organizationPayload(
                restoredDraft,
                pendingOrganization.registration_certificate_file_id ??
                  undefined
              )
            ),
          }
        }
        if (currentConsent?.status !== "REJECTED")
          setExistingConsent(currentConsent)
        setRestored(true)
        setMessage(null)
        const personal = { ...initialDraft, ...accountDraft(active.details) }
        setStep(
          Object.keys(validatePersonal(personal)).length
            ? 0
            : independentSaved ||
                pendingOrganization ||
                (active.details.membership &&
                  status.volunteer.organization_membership_status)
              ? 2
              : 1
        )
      } catch (error) {
        if (!cancelled)
          setMessage(
            error instanceof Error
              ? error.message
              : "Could not load your participation details."
          )
      } finally {
        if (!cancelled) setRestoring(false)
      }
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [restore, restoreAttempt])
  const personalSaved =
    savedDetails &&
    !Object.keys(
      validatePersonal({ ...initialDraft, ...accountDraft(savedDetails) })
    ).length
  const membershipSaved =
    savedDetails?.membership &&
    initialStatus?.volunteer.organization_membership_status
  const organizationSaved =
    membershipSaved ||
    Boolean(requestCheckpoint.current) ||
    Boolean(independent && savedDetails?.country)
  const stageIds = [
    ...(!personalSaved ? [0] : []),
    ...(!organizationSaved ? [1] : []),
    2,
  ]
  const displayStep = steps[step]
  const revisingConsent = existingConsent?.status === "REVISION_REQUIRED"
  const required = directory.data
    ? consentRequired(directory.data.policies, draft.dateOfBirth) &&
      (!existingConsent || revisingConsent)
    : true
  useEffect(() => {
    if (!shouldFocus.current) return
    headingRef.current?.focus({ preventScroll: true })
    containerRef.current?.scrollIntoView({
      block: "start",
      behavior: "instant",
    })
    shouldFocus.current = false
  }, [step, review])
  function update(name: keyof RegistrationDraft, value: string) {
    setDraft((current) =>
      changeLocation(current, name, value, directory.data?.countries ?? [])
    )
    setErrors((current) => ({ ...current, [name]: undefined }))
  }
  function goToStep(next: number) {
    if (pending.current || result || !stageIds.includes(next)) return
    setErrors({})
    setMessage(null)
    shouldFocus.current = true
    setReview(false)
    setStep(next)
  }
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || !directory.data) return
    const nextErrors =
      step === 0
        ? validatePersonal(draft)
        : validateStep(
            step,
            draft,
            consent,
            requestOrganization,
            required,
            independent,
            revisingConsent
          )
    if (step === 1 && requestOrganization && !independent)
      Object.assign(
        nextErrors,
        organizationCertificateErrors(
          draft.registrationStatus,
          organizationDocument,
          requestCheckpoint.current?.record.registration_certificate_file_id
        )
      )
    setErrors(nextErrors)
    const invalid = Object.keys(nextErrors)[0]
    if (invalid) {
      document
        .getElementById(
          invalid === "consent"
            ? "consent-button"
            : invalid === "organizationId"
              ? "organization-search"
              : invalid === "registrationCertificate"
                ? "organizationSupporting-button"
                : invalid
        )
        ?.focus()
      return
    }
    const nextStep = stageIds[stageIds.indexOf(step) + 1]
    if (step === 0 || step === 1) {
      pending.current = true
      setBusy(true)
      setMessage(null)
      try {
        const payload = personalPayload(draft)
        const fields =
          step === 0
            ? Object.fromEntries(
                Object.entries(payload).filter(
                  ([key]) => !["country_id", "location_id"].includes(key)
                )
              )
            : {
                country_id: payload.country_id,
                location_id: payload.location_id,
                address_text: draft.address.trim() || null,
              }
        await registrationRequest("/me/portfolio/personal", "PATCH", fields)
        if (step === 0)
          await registrationRequest("/me/portfolio/participation", "PATCH", {
            qualification_id: draft.qualification || null,
          })
        if (step === 1) {
          const current = await session.restore()
          await persistOrganization(current.account.id)
        }
        const refreshed = await session.restore()
        setSavedDetails(refreshed.details)
        setInitialStatus(
          await registrationRequest<OnboardingStatus>("/me/onboarding-status")
        )
        await queryClient.invalidateQueries({ queryKey: ["onboarding"] })
      } catch (error) {
        setMessage(
          error instanceof Error
            ? error.message
            : "Could not save your details."
        )
        return
      } finally {
        pending.current = false
        setBusy(false)
      }
    }
    if (nextStep !== undefined) goToStep(nextStep)
    else {
      shouldFocus.current = true
      setReview(true)
    }
  }
  async function persistOrganization(ownerId: string) {
    let organization: OrganizationRequest | null = null
    let membership: Membership | null = null
    let canonicalId: string | null = independent
      ? null
      : draft.organizationId || null
    if (requestOrganization && !independent) {
      const fileId =
        requestCheckpoint.current?.record.registration_certificate_file_id ??
        (organizationDocument && draft.registrationStatus === "REGISTERED"
          ? await uploadDocument(
              organizationDocument,
              "ORGANIZATION_REGISTRATION_CERTIFICATE",
              ownerId
            )
          : undefined)
      const payload = organizationPayload(draft, fileId)
      const key = JSON.stringify(payload)
      if (requestCheckpoint.current && requestCheckpoint.current.key !== key)
        throw new Error(
          "Your organization / institution request is saved. Continue with its saved details while it is reviewed."
        )
      organization =
        requestCheckpoint.current?.record ??
        (await submitOrganization(payload).catch((error: unknown) => {
          const fields = apiFieldErrors(error, organizationDraftErrorAliases)
          if (Object.keys(fields).length) {
            setErrors(fields)
            setReview(false)
            setStep(1)
            focusFormError(fields)
          }
          throw error
        }))
      requestCheckpoint.current = { key, record: organization }
      canonicalId = organization.approved_organization_id
    }
    if (canonicalId && !membershipSaved)
      membership = await submitMembership(canonicalId)
    return { organization, membership, canonicalId }
  }
  async function submit() {
    if (pending.current || result || !directory.data) return
    const combined = Object.assign(
      {},
      ...stageIds
        .filter((index) => index >= 0)
        .map((index) =>
          index === 0
            ? validatePersonal(draft)
            : validateStep(
                index,
                draft,
                consent,
                requestOrganization,
                required,
                independent,
                revisingConsent
              )
        )
    )
    if (requestOrganization && !independent)
      Object.assign(
        combined,
        organizationCertificateErrors(
          draft.registrationStatus,
          organizationDocument,
          requestCheckpoint.current?.record.registration_certificate_file_id
        )
      )
    if (Object.keys(combined).length) {
      setErrors(combined)
      setReview(false)
      setStep(0)
      return
    }
    pending.current = true
    setBusy(true)
    setMessage(null)
    try {
      const authenticated = await session.restore()
      if (!authenticated.account.verified)
        throw new Error("Verify your email before continuing.")
      const ownerId = authenticated.account.id
      const currentStatus = await registrationRequest<OnboardingStatus>(
        "/me/onboarding-status"
      )
      if (!currentStatus.volunteer.volunteer_role)
        await registrationRequest("/me/volunteer-registration", "POST")
      const personal = {
        ...personalPayload(draft),
        address_text: draft.address.trim() || null,
      }
      const baseline = savedDetails?.profile
      const personalChanges = baseline
        ? Object.fromEntries(
            Object.entries(personal).filter(
              ([key, value]) => baseline[key as keyof typeof baseline] !== value
            )
          )
        : personal
      if (Object.keys(personalChanges).length)
        await registrationRequest(
          "/me/portfolio/personal",
          "PATCH",
          personalChanges
        )
      const volunteer: Record<string, unknown> = {}
      const previousVolunteer = savedDetails?.participation
      if (previousVolunteer?.motivation !== (draft.motivation.trim() || null))
        volunteer.motivation = draft.motivation.trim() || null
      if (previousVolunteer?.volunteer_term_id !== draft.volunteerTerm)
        volunteer.volunteer_term_id = draft.volunteerTerm
      volunteer.qualification_id = draft.qualification || null
      if (Object.keys(volunteer).length)
        await registrationRequest(
          "/me/portfolio/participation",
          "PATCH",
          volunteer
        )
      const { organization, membership, canonicalId } =
        await persistOrganization(ownerId)
      let savedConsent = consentCheckpoint.current ?? existingConsent
      if (!savedConsent) {
        try {
          const current = await registrationRequest<Consent>(
            "/me/volunteer-consent"
          )
          if (current.status !== "REJECTED") {
            setExistingConsent(current)
            if (consent)
              throw new Error(
                "A consent record is already on file. Choose to use it below, or manage its revision before uploading a replacement."
              )
            savedConsent = current
          }
        } catch (problem) {
          if (!(problem instanceof ApiError) || problem.status !== 404)
            throw problem
        }
      }
      if (revisingConsent) {
        const current = await registrationRequest<Consent>(
          "/me/volunteer-consent"
        )
        if (current.status === "REVISION_REQUIRED") {
          const fileId = consent
            ? await uploadDocument(consent, "GUARDIAN_CONSENT", ownerId)
            : undefined
          await registrationRequest("/me/volunteer-consent", "PATCH", {
            guardian_name: draft.guardianName.trim(),
            guardian_relationship: draft.guardianRelationship.trim(),
            guardian_phone: phoneForApi(draft.guardianPhone),
            guardian_email: draft.guardianEmail.trim() || null,
            ...(fileId ? { document_file_id: fileId } : {}),
          })
          savedConsent = await registrationRequest<Consent>(
            "/me/volunteer-consent/resubmit",
            "POST"
          )
        } else {
          savedConsent = current
        }
        consentCheckpoint.current = savedConsent
      }
      if (consent && !savedConsent) {
        const fileId = await uploadDocument(
          consent,
          "GUARDIAN_CONSENT",
          ownerId
        )
        try {
          savedConsent = await registrationRequest<Consent>(
            "/me/volunteer-consent",
            "POST",
            {
              guardian_name: draft.guardianName.trim(),
              guardian_relationship: draft.guardianRelationship.trim(),
              guardian_phone: phoneForApi(draft.guardianPhone),
              guardian_email: draft.guardianEmail.trim() || null,
              document_file_id: fileId,
              organization_id: canonicalId,
            }
          )
        } catch (problem) {
          if (
            problem instanceof ApiError &&
            (problem.status === 0 || problem.status === 409)
          ) {
            const current = await registrationRequest<Consent>(
              "/me/volunteer-consent"
            )
            if (current.document_file_id === fileId) savedConsent = current
            else throw problem
          } else throw problem
        }
        consentCheckpoint.current = savedConsent
      }
      const status = await registrationRequest<OnboardingStatus>(
        "/me/onboarding-status"
      )
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
      await queryClient.invalidateQueries({ queryKey: ["onboarding"] })
      setResult({ membership, organization, consent: savedConsent, status })
    } catch (problem) {
      setMessage(
        problem instanceof Error
          ? problem.message
          : "Registration could not be completed. You can retry the remaining steps."
      )
    } finally {
      pending.current = false
      setBusy(false)
    }
  }
  function field(
    name: keyof RegistrationDraft,
    label: string,
    props: Omit<
      React.ComponentProps<typeof RegistrationField>,
      "name" | "label" | "value" | "onChange" | "error"
    > = {}
  ) {
    const countryField = phoneCountryField(name)
    return (
      <RegistrationField
        key={name}
        {...props}
        disabled={busy || props.disabled}
        name={name}
        label={label}
        value={draft[name]}
        error={errors[name]}
        onChange={update}
        phoneCountry={countryField ? draft[countryField] : undefined}
        onPhoneCountryChange={
          countryField ? (country) => update(countryField, country) : undefined
        }
      />
    )
  }
  if (restoring || !restored)
    return (
      <div className="w-full space-y-4" role={message ? "alert" : "status"}>
        <p>{message ?? "Loading your saved participation details…"}</p>
        {message && (
          <Button
            onClick={() => {
              setRestoring(true)
              setRestoreAttempt((value) => value + 1)
            }}
          >
            Try again
          </Button>
        )}
      </div>
    )
  if (initialStatus?.volunteer.eligible_for_participation && !result)
    return (
      <Card>
        <CardContent className="space-y-4">
          <h2 className="text-lg font-semibold">You’re ready to participate</h2>
          <p className="text-sm text-muted-foreground">
            Your participation requirements are complete. Each event checks its
            audience, age, capacity and registration dates.
          </p>
          <Button
            nativeButton={false}
            role="link"
            render={<Link href="/dashboard/volunteer-events" />}
          >
            Explore events
          </Button>
        </CardContent>
      </Card>
    )
  const districtName =
    directory.data?.districts.find((row) => row.id === draft.dzongkhag)?.name ??
    ""
  if (result)
    return (
      <Card>
        <CardContent>
          <h2 className="text-xl font-semibold">Participation details saved</h2>
          <p role="status" className="mt-3 text-sm leading-6">
            Your details are saved to your existing VMIS account. Your other
            roles and appointments are unchanged.
          </p>
          {result.organization && (
            <p className="mt-3 text-sm">
              Your organization / institution request is{" "}
              {result.organization.status.toLowerCase()}. Affiliation can be
              completed after approval.
            </p>
          )}
          {result.membership && (
            <p className="mt-3 text-sm">
              Organization / Institution membership:{" "}
              {result.membership.status.toLowerCase()}.
            </p>
          )}
          {result.consent && (
            <p className="mt-3 text-sm">
              Parent or guardian consent: {result.consent.status.toLowerCase()}.
            </p>
          )}
          <p className="mt-4 text-sm text-muted-foreground">
            {result.status.volunteer.eligible_for_participation
              ? "You meet the current participation requirements."
              : "Participation becomes available once the required membership and consent reviews are complete."}
          </p>
          <Button
            className="mt-5"
            nativeButton={false}
            render={<Link href="/dashboard" />}
          >
            Go to your account
          </Button>
        </CardContent>
      </Card>
    )
  return (
    <div ref={containerRef} className="w-full min-w-0 scroll-mt-28">
      <ApplicationProgress
        steps={stageIds.map((id) => ({
          id: String(id),
          label: steps[id].label,
        }))}
        current={Math.max(0, stageIds.indexOf(step))}
        review={review}
        onChange={(index) => goToStep(stageIds[index])}
        ariaLabel="Participation setup progress"
        disabled={busy}
      />
      {directory.isPending && (
        <p role="status" className="mb-5 text-sm">
          Loading registration options…
        </p>
      )}
      {directory.isError && (
        <Alert role="alert" variant="destructive" className="mb-5">
          <AlertDescription>
            {directory.error.message}
            <Button
              type="button"
              variant="ghost"
              onClick={() => void directory.refetch()}
            >
              Try again
            </Button>
          </AlertDescription>
        </Alert>
      )}
      {message && (
        <Alert role="alert" variant="destructive" className="mb-5">
          <AlertDescription>{message}</AlertDescription>
        </Alert>
      )}
      {review ? (
        <>
          <Card>
            <CardContent>
              <h2
                ref={headingRef}
                tabIndex={-1}
                className="text-xl font-semibold outline-none"
              >
                Review your participation details.
              </h2>
              <dl className="mt-6 grid gap-4 text-sm">
                {[
                  [
                    "Name",
                    [draft.firstName, draft.middleName, draft.lastName]
                      .map((name) => name.trim())
                      .filter(Boolean)
                      .join(" "),
                  ],
                  ["Gender", draft.gender],
                  ["Date of birth", draft.dateOfBirth],
                  ["Phone", draft.phone],
                  ["Marital status", draft.maritalStatus],
                  [
                    "Qualification",
                    directory.data?.qualifications.find(
                      (row) => row.id === draft.qualification
                    )?.name,
                  ],
                  [
                    "Country",
                    directory.data?.countries.find(
                      (row) => row.id === draft.country
                    )?.name,
                  ],
                  ["Dzongkhag", districtName],
                  ["Organization / Institution", draft.organizationName],
                  [
                    "Address details",
                    draft.countryCode === "BT" ? null : draft.address,
                  ],
                  [
                    "Volunteer term",
                    directory.data?.volunteerTerms.find(
                      (row) => row.id === draft.volunteerTerm
                    )?.name,
                  ],
                  ["Motivation", draft.motivation],
                  ["Consent form", consent?.name],
                  ["Parent or guardian", draft.guardianName],
                  ["Email", session.account?.email ?? draft.email],
                ]
                  .filter(([, value]) => value)
                  .map(([label, value]) => (
                    <div
                      key={label}
                      className="grid gap-1 border-b pb-3 last:border-0 sm:grid-cols-[180px_minmax(0,1fr)]"
                    >
                      <dt className="text-muted-foreground">{label}</dt>
                      <dd className="min-w-0 break-words whitespace-pre-wrap">
                        {value}
                      </dd>
                    </div>
                  ))}
              </dl>
            </CardContent>
          </Card>
          {existingConsent && (
            <Alert role="status" className="mt-5">
              <AlertDescription>
                Your current consent is {existingConsent.status.toLowerCase()}.{" "}
                <Button
                  type="button"
                  variant="ghost"
                  disabled={busy}
                  onClick={() => {
                    setConsent(null)
                    setMessage(null)
                  }}
                >
                  Use the consent already on file
                </Button>
              </AlertDescription>
            </Alert>
          )}
          <div className="mt-5 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => goToStep(stageIds[0])}
            >
              <ArrowLeft aria-hidden="true" />
              Edit details
            </Button>
            <Button
              type="button"
              disabled={
                busy ||
                !directory.data ||
                Boolean(session.account && !session.account.verified)
              }
              onClick={() => void submit()}
            >
              {busy
                ? "Saving participation details…"
                : "Save participation details"}
            </Button>
          </div>
          {session.account && (
            <p className="mt-3 text-xs text-muted-foreground">
              Your account is ready. Retrying continues the remaining steps with
              this account.
            </p>
          )}
        </>
      ) : (
        <form noValidate onSubmit={handleSubmit} aria-busy={busy}>
          <Alert role="note" className="mb-6">
            <Info aria-hidden="true" />
            <AlertTitle>
              <h2 ref={headingRef} tabIndex={-1} className="outline-none">
                {displayStep.title}
              </h2>
            </AlertTitle>
            <AlertDescription>{displayStep.description}</AlertDescription>
          </Alert>
          <FieldGroup>
            {step === 0 && (
              <>
                <p className="text-sm text-muted-foreground">
                  Account name:{" "}
                  {[draft.firstName, draft.middleName, draft.lastName]
                    .filter(Boolean)
                    .join(" ")}
                  . You can update your name from My profile.
                </p>
                <div className="grid gap-5 sm:grid-cols-2">
                  {field("gender", "Gender", {
                    required: true,
                    options: genders,
                  })}
                  {field("dateOfBirth", "Date of birth", {
                    required: true,
                    type: "date",
                    max: todayDate(),
                    autoComplete: "bday",
                  })}
                </div>
                {field("phone", "Phone number", {
                  required: true,
                  type: "tel",
                  maxLength: 30,
                })}
                {field("maritalStatus", "Marital status", {
                  options: maritalStatuses,
                })}
                {field("qualification", "Highest qualification", {
                  options:
                    directory.data?.qualifications.map((row) => ({
                      label: row.name,
                      value: row.id,
                    })) ?? [],
                  disabled: busy || directory.isPending,
                })}
              </>
            )}
            {step === 1 && directory.data && (
              <>
                {directory.data.policies.allow_independent_volunteers && (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => setIndependent((current) => !current)}
                  >
                    {independent
                      ? "Register with an organization / institution"
                      : "Register without an organization / institution"}
                  </Button>
                )}
                {independent ? (
                  <RegistrationLocationFields
                    draft={draft}
                    countries={directory.data.countries}
                    districts={directory.data.districts}
                    onChange={update}
                    errors={errors}
                    disabled={busy}
                  />
                ) : (
                  <CoordinatorScope
                    kind="cluster"
                    draft={draft}
                    errors={errors}
                    requestOrganization={requestOrganization}
                    onRequestChange={setRequestOrganization}
                    onSelectOrganization={(organization) => {
                      update("organizationId", organization.id)
                      update("organizationName", organization.name)
                    }}
                    onLogoChange={(id) => update("organizationLogoFileId", id)}
                    onLogoBusyChange={setBusy}
                    supportingFile={organizationDocument}
                    onSupportingChange={(file) => {
                      setOrganizationDocument(file)
                      setErrors((current) => ({
                        ...current,
                        registrationCertificate: undefined,
                      }))
                    }}
                    field={field}
                    districts={directory.data.districts}
                    countries={directory.data.countries}
                    onLocationChange={update}
                    organizationTypes={directory.data.organizationTypes}
                    disabled={busy}
                  />
                )}
                {draft.countryCode !== "BT" &&
                  field("address", "Address details (optional)", {
                    type: "textarea",
                    maxLength: 2000,
                  })}
              </>
            )}
            {step === 2 && (
              <>
                {field("volunteerTerm", "Volunteer term", {
                  required: true,
                  options:
                    directory.data?.volunteerTerms.map((row) => ({
                      label: row.name,
                      value: row.id,
                    })) ?? [],
                  description:
                    directory.data && !directory.data.volunteerTerms.length
                      ? "No active volunteer terms are available. Please contact support."
                      : undefined,
                })}
                {field("motivation", "Why would you like to join Y-VIA?", {
                  type: "textarea",
                  maxLength: 2000,
                })}
                {revisingConsent && (
                  <p className="text-sm text-muted-foreground">
                    Your reviewer requested corrections:{" "}
                    {existingConsent?.review_comment ||
                      "Review your consent details."}{" "}
                    The document already on file is kept unless you choose a
                    replacement.
                  </p>
                )}
                {existingConsent && !revisingConsent ? (
                  <p className="text-sm text-muted-foreground">
                    Consent already on file:{" "}
                    {existingConsent.status.toLowerCase()}.
                  </p>
                ) : (
                  <ConsentUpload
                    file={consent}
                    error={errors.consent}
                    required={required && !revisingConsent}
                    disabled={busy}
                    onChange={(file) => {
                      setConsent(file)
                      setErrors((current) => ({
                        ...current,
                        consent: undefined,
                      }))
                    }}
                  />
                )}
                {(consent || revisingConsent) && (
                  <>
                    {field("guardianName", "Parent or guardian name", {
                      required: true,
                      maxLength: 150,
                    })}
                    {field("guardianRelationship", "Relationship to you", {
                      required: true,
                      maxLength: 100,
                    })}
                    {field("guardianPhone", "Guardian phone number", {
                      required: true,
                      type: "tel",
                      maxLength: 30,
                    })}
                    {field("guardianEmail", "Guardian email (optional)", {
                      type: "email",
                    })}
                  </>
                )}
                <p className="text-xs leading-5 text-muted-foreground">
                  Read the{" "}
                  <Link
                    href="/resources"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-medium text-primary-text underline underline-offset-4"
                  >
                    Y-VIA safeguarding guidance
                  </Link>{" "}
                  before taking part.
                </p>
              </>
            )}
          </FieldGroup>
          {step === 1 && requestOrganization && !independent && (
            <p className="mt-5 text-sm text-muted-foreground">
              Saving this step sends your organization request for review. You
              can finish your remaining participation details while it is
              reviewed.
            </p>
          )}
          <div className="mt-7 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
            {stageIds.indexOf(step) > 0 ? (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => goToStep(stageIds[stageIds.indexOf(step) - 1])}
              >
                <ArrowLeft aria-hidden="true" />
                Previous
              </Button>
            ) : null}
            <Button type="submit" disabled={busy || !directory.data}>
              {busy
                ? "Saving…"
                : step === 2
                  ? "Review participation details"
                  : "Save and continue"}
              <ArrowRight aria-hidden="true" />
            </Button>
          </div>
        </form>
      )}
    </div>
  )
}
