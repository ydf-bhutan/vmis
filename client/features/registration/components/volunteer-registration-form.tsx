"use client"
import { useEffect, useRef, useState, type FormEvent } from "react"
import Link from "next/link"
import { ArrowLeft, ArrowRight, Info } from "lucide-react"
import { Alert, AlertTitle, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { FieldGroup } from "@/components/ui/field"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ConsentUpload } from "@/features/registration/components/consent-upload"
import { ApplicationProgress } from "@/features/registration/components/application-progress"
import { CoordinatorScope } from "@/features/registration/components/coordinator-scope"
import { EmailVerification } from "@/features/registration/components/email-verification"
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
  uploadDocument,
} from "@/features/registration/api/registration-api"
import { useRegistrationAccount } from "@/features/registration/hooks/use-registration-account"
import { useRegistrationDirectory } from "@/features/registration/hooks/use-registration-directory"
import { RegistrationLocationFields } from "./registration-location-fields"
import { changeLocation } from "../lib/location-draft"
import { ApiError } from "@/lib/api/http"
import {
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
  const [step, setStep] = useState(0)
  const [draft, setDraft] = useState<RegistrationDraft>(initialDraft)
  const [consent, setConsent] = useState<File | null>(null)
  const [organizationDocument, setOrganizationDocument] = useState<File | null>(
    null
  )
  const [requestOrganization, setRequestOrganization] = useState(false)
  const [independent, setIndependent] = useState(false)
  const [mode, setMode] = useState<"new" | "existing">("new")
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
  const required = directory.data
    ? consentRequired(directory.data.policies, draft.dateOfBirth) &&
      !existingConsent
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
    if (pending.current || result) return
    setErrors({})
    setMessage(null)
    shouldFocus.current = true
    setReview(false)
    setStep(next)
  }
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || !directory.data) return
    const nextErrors =
      step === 3 && session.account
        ? {}
        : validateStep(
            step,
            draft,
            consent,
            requestOrganization,
            required,
            mode,
            independent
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
              : invalid
        )
        ?.focus()
      return
    }
    if (step < steps.length - 1) goToStep(step + 1)
    else {
      shouldFocus.current = true
      setReview(true)
    }
  }
  async function submit() {
    if (pending.current || result || !directory.data) return
    const combined = Object.assign(
      {},
      ...[0, 1, 2].map((index) =>
        validateStep(
          index,
          draft,
          consent,
          requestOrganization,
          required,
          mode,
          independent
        )
      ),
      session.account
        ? {}
        : validateStep(3, draft, consent, requestOrganization, required, mode)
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
      const authenticated = await session.authenticate(
        "volunteer",
        mode,
        {
          email: draft.email,
          username: draft.username,
          password: draft.password,
          first_name: draft.firstName.trim(),
          middle_name: draft.middleName.trim() || null,
          last_name: draft.lastName.trim() || null,
        },
        () =>
          setDraft((current) => ({
            ...current,
            password: "",
            confirmPassword: "",
          }))
      )
      if (!authenticated.account.verified) return
      const ownerId = authenticated.account.id
      await registrationRequest("/me/profile", "PATCH", {
        ...personalPayload(draft),
        address_text: draft.address.trim() || null,
      })
      await registrationRequest("/me/volunteer-profile", "PATCH", {
        education_details:
          directory.data.qualifications.find(
            (row) => row.id === draft.qualification
          )?.name ?? null,
        motivation: draft.motivation.trim() || null,
        volunteer_term_id: draft.volunteerTerm,
      })
      let organization: OrganizationRequest | null = null
      let membership: Membership | null = null
      let canonicalId: string | null = independent
        ? null
        : draft.organizationId || null
      if (requestOrganization && !independent) {
        const fileId = organizationDocument
          ? await uploadDocument(
              organizationDocument,
              "ORGANIZATION_DOCUMENT",
              ownerId
            )
          : undefined
        const payload = organizationPayload(draft, fileId)
        const key = JSON.stringify(payload)
        if (requestCheckpoint.current && requestCheckpoint.current.key !== key)
          throw new Error(
            "Your organization request has already been saved. Continue with the saved details before changing the organization."
          )
        organization =
          requestCheckpoint.current?.record ??
          (await submitOrganization(payload))
        requestCheckpoint.current = { key, record: organization }
        canonicalId = organization.approved_organization_id
      }
      if (canonicalId) membership = await submitMembership(canonicalId)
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
  const districtName =
    directory.data?.districts.find((row) => row.id === draft.dzongkhag)?.name ??
    ""
  if (result)
    return (
      <Card>
        <CardContent>
          <h2 className="text-xl font-semibold">
            Volunteer registration submitted
          </h2>
          <p role="status" className="mt-3 text-sm leading-6">
            Your account and Volunteer details are saved.
          </p>
          {result.organization && (
            <p className="mt-3 text-sm">
              Your organization request is{" "}
              {result.organization.status.toLowerCase()}. Affiliation can be
              completed after approval.
            </p>
          )}
          {result.membership && (
            <p className="mt-3 text-sm">
              Organization membership: {result.membership.status.toLowerCase()}.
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
    <div
      ref={containerRef}
      className="mx-auto w-full max-w-[600px] scroll-mt-28"
    >
      <ApplicationProgress
        steps={steps.map((item, index) => ({
          id: String(index),
          label: item.label,
        }))}
        current={step}
        review={review}
        onChange={goToStep}
        ariaLabel="Registration progress"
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
              variant="link"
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
                Review your registration.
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
                  ["Organization", draft.organizationName],
                  ["Current address", draft.address],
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
          {session.account && !session.account.verified && (
            <div className="mt-5">
              <EmailVerification
                email={session.account.email}
                onVerified={session.markVerified}
              />
            </div>
          )}
          {existingConsent && (
            <Alert role="status" className="mt-5">
              <AlertDescription>
                Your current consent is {existingConsent.status.toLowerCase()}.{" "}
                <Button
                  type="button"
                  variant="link"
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
          <div className="mt-5 flex flex-wrap justify-between gap-3">
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => goToStep(0)}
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
                ? "Saving registration…"
                : session.account
                  ? "Finish registration"
                  : mode === "new"
                    ? "Create account and submit"
                    : "Sign in and submit"}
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
                {steps[step].title}
              </h2>
            </AlertTitle>
            <AlertDescription>{steps[step].description}</AlertDescription>
          </Alert>
          <FieldGroup>
            {step === 0 && (
              <>
                <div className="grid gap-5 sm:grid-cols-3">
                  {field("firstName", "First name", {
                    required: true,
                    maxLength: 100,
                    autoComplete: "given-name",
                  })}
                  {field("middleName", "Middle name", {
                    maxLength: 100,
                    autoComplete: "additional-name",
                  })}
                  {field("lastName", "Last name", {
                    maxLength: 100,
                    autoComplete: "family-name",
                  })}
                </div>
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
                      ? "Register with an organization"
                      : "Register without an organization"}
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
                    supportingFile={organizationDocument}
                    onSupportingChange={setOrganizationDocument}
                    field={field}
                    districts={directory.data.districts}
                    countries={directory.data.countries}
                    onLocationChange={update}
                    organizationTypes={directory.data.organizationTypes}
                    disabled={busy}
                  />
                )}
                {field("address", "Current address", {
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
                {existingConsent ? (
                  <p className="text-sm text-muted-foreground">
                    Consent already on file:{" "}
                    {existingConsent.status.toLowerCase()}.
                  </p>
                ) : (
                  <ConsentUpload
                    file={consent}
                    error={errors.consent}
                    required={required}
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
                {consent && (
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
            {step === 3 &&
              (session.account ? (
                <p role="status" className="text-sm">
                  Signed in as {session.account.email}. This registration uses
                  the same account.
                </p>
              ) : (
                <Tabs
                  value={mode}
                  onValueChange={(value) => {
                    if (value === "new" || value === "existing") {
                      setMode(value)
                      setErrors({})
                    }
                  }}
                >
                  <TabsList className="w-full">
                    <TabsTrigger value="new">I&apos;m new to VMIS</TabsTrigger>
                    <TabsTrigger value="existing">
                      I have an account
                    </TabsTrigger>
                  </TabsList>
                  <TabsContent value="new">
                    <FieldGroup>
                      {field("username", "Username", {
                        required: true,
                        maxLength: 100,
                        autoComplete: "username",
                      })}
                      {field("email", "Email address", {
                        required: true,
                        type: "email",
                        autoComplete: "email",
                      })}
                      {field("password", "Password", {
                        required: true,
                        type: "password",
                        autoComplete: "new-password",
                        description: "Use 12–128 characters.",
                      })}
                      {field("confirmPassword", "Confirm password", {
                        required: true,
                        type: "password",
                        autoComplete: "new-password",
                      })}
                    </FieldGroup>
                  </TabsContent>
                  <TabsContent value="existing">
                    <FieldGroup>
                      {field("email", "Email address", {
                        required: true,
                        type: "email",
                        autoComplete: "username",
                      })}
                      {field("password", "Password", {
                        required: true,
                        type: "password",
                        autoComplete: "current-password",
                      })}
                    </FieldGroup>
                  </TabsContent>
                </Tabs>
              ))}
          </FieldGroup>
          <div className="mt-7 flex flex-wrap justify-between gap-3">
            {step > 0 ? (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => goToStep(step - 1)}
              >
                <ArrowLeft aria-hidden="true" />
                Previous
              </Button>
            ) : (
              <span />
            )}
            <Button type="submit" disabled={busy || !directory.data}>
              {step === steps.length - 1 ? "Review registration" : "Continue"}
              <ArrowRight aria-hidden="true" />
            </Button>
          </div>
        </form>
      )}
    </div>
  )
}
