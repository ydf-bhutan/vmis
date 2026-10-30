"use client"
import { useEffect, useRef, useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { ArrowLeft, ArrowRight, Info } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Alert, AlertTitle, AlertDescription } from "@/components/ui/alert"
import { Card, CardContent } from "@/components/ui/card"
import { FieldGroup } from "@/components/ui/field"
import { ApplicationProgress } from "@/features/registration/components/application-progress"
import { CoordinatorAccount } from "@/features/registration/components/coordinator-account"
import { EmailVerification } from "@/features/registration/components/email-verification"
import { CoordinatorReview } from "@/features/registration/components/coordinator-review"
import { CoordinatorScope } from "@/features/registration/components/coordinator-scope"
import { DocumentUpload } from "@/features/registration/components/document-upload"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { phoneCountryField } from "@/features/registration/lib/phone"
import type { RenderCoordinatorField } from "@/features/registration/components/coordinator-fields"
import {
  applicationSteps,
  initialCoordinatorDraft,
} from "@/features/registration/data/coordinator-options"
import {
  genders,
  maritalStatuses,
} from "@/features/registration/data/registration-options"
import { validateCoordinatorStep } from "@/features/registration/lib/coordinator-validation"
import { todayDate } from "@/features/registration/lib/validation"
import {
  personalPayload,
  organizationPayload,
} from "@/features/registration/lib/payloads"
import {
  submitApplication,
  submitOrganization,
} from "@/features/registration/lib/submission"
import {
  registrationRequest,
  uploadDocument,
} from "@/features/registration/api/registration-api"
import { useRegistrationDirectory } from "@/features/registration/hooks/use-registration-directory"
import { accountDraft } from "../lib/account-draft"
import { ApiError } from "@/lib/api/http"
import { useRegistrationAccount } from "@/features/registration/hooks/use-registration-account"
import { changeLocation } from "../lib/location-draft"
import type {
  ApplicationDocuments,
  ApplicationErrors,
  CoordinatorDraft,
  CoordinatorKind,
} from "@/features/registration/types/coordinator-application"
import type {
  Application,
  OrganizationRequest,
} from "@/features/registration/types/api"

export function CoordinatorApplicationForm({
  kind,
}: {
  kind: CoordinatorKind
}) {
  const router = useRouter()
  const [index, setIndex] = useState(0)
  const [draft, setDraft] = useState<CoordinatorDraft>(initialCoordinatorDraft)
  const [errors, setErrors] = useState<ApplicationErrors>({})
  const [requestOrganization, setRequestOrganization] = useState(false)
  const [documents, setDocuments] = useState<ApplicationDocuments>({
    organizationSupporting: null,
    expressionOfInterest: null,
    pseaCertificate: null,
  })
  const [review, setReview] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [saved, setSaved] = useState<Application | null>(null)
  const [hasOrganizationRequest, setHasOrganizationRequest] = useState(false)
  const organizationRequest = useRef<{
    key: string
    record: OrganizationRequest
  } | null>(null)
  const pending = useRef(false)
  const headingRef = useRef<HTMLHeadingElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const shouldFocus = useRef(false)
  const directory = useRegistrationDirectory()
  const session = useRegistrationAccount()
  const [restoring, setRestoring] = useState(true)
  const [restoreAttempt, setRestoreAttempt] = useState(0)
  const [restoreError, setRestoreError] = useState("")
  const restore = session.restore
  useEffect(() => {
    let cancelled = false
    void restore()
      .then((active) => {
        if (cancelled) return
        setDraft((current) => ({ ...current, ...accountDraft(active.details) }))
        setIndex(active.account.verified ? 2 : 1)
      })
      .catch((error) => {
        if (!cancelled && !(error instanceof ApiError && error.status === 401))
          setRestoreError(
            error instanceof Error
              ? error.message
              : "Could not restore your account."
          )
      })
      .finally(() => {
        if (!cancelled) setRestoring(false)
      })
    return () => {
      cancelled = true
    }
  }, [restore, restoreAttempt])
  const steps = applicationSteps(kind)
  const current = steps[index]
  const verified = session.account?.verified === true
  useEffect(() => {
    if (!shouldFocus.current) return
    headingRef.current?.focus({ preventScroll: true })
    containerRef.current?.scrollIntoView({
      block: "start",
      behavior: "instant",
    })
    shouldFocus.current = false
  }, [index, review])
  function update(name: keyof CoordinatorDraft, value: string) {
    setDraft((previous) =>
      changeLocation(previous, name, value, directory.data?.countries ?? [])
    )
    setErrors((previous) => ({ ...previous, [name]: undefined }))
  }
  function goToStep(next: number) {
    if (pending.current || saved || (session.account && next === 0)) return
    setErrors({})
    setMessage(null)
    shouldFocus.current = true
    setReview(false)
    setIndex(next)
  }
  function showErrors(next: ApplicationErrors) {
    setErrors(next)
    const first = Object.keys(next)[0]
    if (first)
      document
        .getElementById(
          first === "organizationId" ? "organization-search" : first
        )
        ?.focus()
    return Boolean(first)
  }
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || !directory.data) return
    setMessage(null)
    if (
      current.id === "account" &&
      !session.account &&
      showErrors(
        validateCoordinatorStep(current.id, draft, kind, requestOrganization)
      )
    )
      return
    if (
      current.id !== "account" &&
      showErrors(
        validateCoordinatorStep(current.id, draft, kind, requestOrganization)
      )
    )
      return
    if (current.id === "verification" && !verified) {
      setMessage("Verify your email to continue.")
      return
    }
    if (current.id === "account") {
      pending.current = true
      setBusy(true)
      try {
        const result = await session.register(
          "applicant",
          {
            email: draft.email,
            password: draft.password,
            first_name: draft.firstName.trim(),
            middle_name: draft.middleName.trim() || null,
            last_name: draft.lastName.trim() || null,
          },
          () =>
            setDraft((previous) => ({
              ...previous,
              password: "",
              confirmPassword: "",
            }))
        )
        if (result.details)
          setDraft((previous) => ({
            ...previous,
            ...accountDraft(result.details),
          }))
        shouldFocus.current = true
        setIndex(index + 1)
      } catch (problem) {
        setMessage(
          problem instanceof Error
            ? problem.message
            : "Unable to continue with your account."
        )
      } finally {
        pending.current = false
        setBusy(false)
      }
      return
    }
    if (
      current.id === "application" &&
      directory.data.policies.coordinator_documents_required &&
      !documents.expressionOfInterest
    ) {
      setErrors({
        expressionOfInterest: "Add your supporting letter to continue.",
      })
      return
    }
    if (index < steps.length - 1) goToStep(index + 1)
    else {
      shouldFocus.current = true
      setReview(true)
    }
  }
  async function submit() {
    if (pending.current || saved || !session.account || !directory.data) return
    const allErrors = Object.assign(
      {},
      ...(["details", "scope", "application"] as const).map((step) =>
        validateCoordinatorStep(step, draft, kind, requestOrganization)
      )
    ) as ApplicationErrors
    if (showErrors(allErrors)) {
      setReview(false)
      setIndex(steps.findIndex((step) => step.id === "details"))
      return
    }
    if (
      directory.data.policies.coordinator_documents_required &&
      !documents.expressionOfInterest
    ) {
      setReview(false)
      setIndex(steps.length - 1)
      setErrors({ expressionOfInterest: "Add your supporting letter." })
      return
    }
    if (
      directory.data.policies.coordinator_email_verification_required &&
      !verified
    ) {
      goToStep(1)
      return
    }
    pending.current = true
    setBusy(true)
    setMessage(null)
    try {
      await registrationRequest("/me/profile", "PATCH", personalPayload(draft))
      let target: Record<string, string>
      if (kind === "dzongkhag")
        target = { administrative_area_id: draft.dzongkhag }
      else if (!requestOrganization)
        target = { organization_id: draft.organizationId }
      else {
        const documentId = documents.organizationSupporting
          ? await uploadDocument(
              documents.organizationSupporting,
              "ORGANIZATION_DOCUMENT",
              session.account.id
            )
          : undefined
        const payload = organizationPayload(draft, documentId)
        const key = JSON.stringify(payload)
        if (
          organizationRequest.current &&
          organizationRequest.current.key !== key
        )
          throw new Error(
            "Your organization request was already submitted. Continue with its saved details or manage that request before changing the organization."
          )
        const record =
          organizationRequest.current?.record ??
          (await submitOrganization(payload))
        organizationRequest.current = { key, record }
        setHasOrganizationRequest(true)
        target = { organization_registration_request_id: record.id }
      }
      const supportingId = documents.expressionOfInterest
        ? await uploadDocument(
            documents.expressionOfInterest,
            "COORDINATOR_DOCUMENT",
            session.account.id
          )
        : null
      const pseaId = documents.pseaCertificate
        ? await uploadDocument(
            documents.pseaCertificate,
            "COORDINATOR_DOCUMENT",
            session.account.id
          )
        : null
      const result = await submitApplication({
        application_type:
          kind === "cluster" ? "ORGANIZATION" : "ADMINISTRATIVE_AREA",
        ...target,
        designation: draft.designation.trim(),
        reason: draft.reason.trim(),
        experience: draft.experience.trim() || null,
        supporting_file_id: supportingId,
        psea_certificate_file_id: pseaId,
      })
      setSaved(result)
    } catch (problem) {
      setMessage(
        problem instanceof Error
          ? problem.message
          : "Your application could not be submitted. You can retry without creating another account."
      )
    } finally {
      pending.current = false
      setBusy(false)
    }
  }
  const field: RenderCoordinatorField = (name, label, options = {}) => {
    const countryField = phoneCountryField(name)
    return (
      <RegistrationField
        key={name}
        {...options}
        disabled={busy}
        name={name}
        label={label}
        value={draft[name]}
        error={errors[name]}
        onChange={update}
        phoneCountry={
          countryField && countryField !== "guardianPhoneCountry"
            ? draft[countryField]
            : undefined
        }
        onPhoneCountryChange={
          countryField && countryField !== "guardianPhoneCountry"
            ? (country) => update(countryField, country)
            : undefined
        }
      />
    )
  }
  if (restoring || restoreError)
    return (
      <div
        className="mx-auto max-w-xl space-y-4"
        role={restoreError ? "alert" : "status"}
      >
        <p>{restoreError || "Checking your account…"}</p>
        {restoreError && (
          <Button
            onClick={() => {
              setRestoreError("")
              setRestoring(true)
              setRestoreAttempt((value) => value + 1)
            }}
          >
            Try again
          </Button>
        )}
      </div>
    )
  const districtName =
    directory.data?.districts.find((row) => row.id === draft.dzongkhag)?.name ??
    ""
  if (saved)
    return (
      <Card>
        <CardContent>
          <h2 tabIndex={-1} className="text-xl font-semibold">
            Application submitted
          </h2>
          <p role="status" className="mt-3 text-sm leading-6">
            Your {kind === "cluster" ? "Cluster" : "Dzongkhag"} Coordinator
            application is {saved.status.toLowerCase()}. You will be notified
            when it is reviewed. Your coordinator role and assignment require
            approval.
          </p>
          {hasOrganizationRequest && (
            <p className="mt-3 text-sm text-muted-foreground">
              Your organization request is reviewed separately before this
              application can be approved.
            </p>
          )}
          <p className="mt-4 text-sm text-muted-foreground">
            You can also participate as a volunteer through this account.
            Complete any missing participation requirements from your dashboard.
          </p>
          <p className="mt-4 text-xs break-all text-muted-foreground">
            Application reference: {saved.id}
          </p>
          <Button
            className="mt-5"
            nativeButton={false}
            render={<Link href="/dashboard/my-coordinator-applications" />}
          >
            View application status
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
        steps={steps}
        current={index}
        review={review}
        onChange={goToStep}
        disabled={busy}
        minimumStep={session.account ? 1 : 0}
      />
      <Alert role="note" className="mb-6">
        <Info aria-hidden="true" />
        <AlertTitle>
          <h2 ref={headingRef} tabIndex={-1} className="outline-none">
            {review ? "Review your application." : current.title}
          </h2>
        </AlertTitle>
        <AlertDescription>
          {review
            ? "Check your details before submitting for review."
            : current.description}
        </AlertDescription>
      </Alert>
      {directory.isPending && (
        <p role="status" className="mb-5 text-sm">
          Loading registration options…
        </p>
      )}
      {directory.isError && (
        <Alert variant="destructive" role="alert" className="mb-5">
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
        <Alert variant="destructive" role="alert" className="mb-5">
          <AlertDescription>{message}</AlertDescription>
        </Alert>
      )}
      {review ? (
        <>
          <CoordinatorReview
            kind={kind}
            draft={draft}
            documents={documents}
            requestOrganization={requestOrganization}
            districtName={districtName}
            countryName={
              directory.data?.countries.find((row) => row.id === draft.country)
                ?.name ?? ""
            }
            qualificationName={
              directory.data?.qualifications.find(
                (row) => row.id === draft.qualification
              )?.name ?? ""
            }
            organizationTypeName={
              directory.data?.organizationTypes.find(
                (row) => row.id === draft.organizationType
              )?.name ?? ""
            }
          />
          <div className="mt-6 flex flex-wrap justify-between gap-3">
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => goToStep(2)}
            >
              <ArrowLeft aria-hidden="true" />
              Edit application
            </Button>
            <Button
              type="button"
              disabled={busy || !directory.data}
              onClick={() => void submit()}
            >
              {busy ? "Submitting…" : "Submit application"}
            </Button>
          </div>
          {hasOrganizationRequest && (
            <p role="status" className="mt-3 text-xs text-muted-foreground">
              Your organization request has been saved. Retrying will continue
              with the same request.
            </p>
          )}
        </>
      ) : (
        <form
          noValidate
          onSubmit={(event) => void handleSubmit(event)}
          aria-busy={busy}
        >
          <FieldGroup>
            {current.id === "account" &&
              (session.account ? (
                <Alert role="status">
                  <AlertDescription>
                    Signed in as {session.account.email}. Continue with the same
                    account.
                  </AlertDescription>
                </Alert>
              ) : (
                <CoordinatorAccount field={field} />
              ))}
            {current.id === "verification" &&
              (verified ? (
                <Alert role="status">
                  <AlertDescription>
                    Your email address is verified. Continue with your
                    application.
                  </AlertDescription>
                </Alert>
              ) : (
                session.account && (
                  <EmailVerification
                    email={session.account.email}
                    verificationToken={session.verificationToken}
                    onVerified={async () => {
                      await session.markVerified()
                      router.replace("/dashboard")
                    }}
                  />
                )
              ))}
            {current.id === "details" && (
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
                  autoComplete: "tel",
                })}
                {field("designation", "Current designation / position", {
                  required: true,
                  maxLength: 255,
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
                })}
              </>
            )}
            {current.id === "scope" && directory.data && (
              <CoordinatorScope
                kind={kind}
                draft={draft}
                errors={errors}
                requestOrganization={requestOrganization}
                onRequestChange={(value) => {
                  setRequestOrganization(value)
                  setErrors({})
                }}
                onSelectOrganization={(organization) => {
                  update("organizationId", organization.id)
                  update("organizationName", organization.name)
                }}
                supportingFile={documents.organizationSupporting}
                onSupportingChange={(file) =>
                  setDocuments((previous) => ({
                    ...previous,
                    organizationSupporting: file,
                  }))
                }
                field={field}
                districts={directory.data.districts}
                countries={directory.data.countries}
                onLocationChange={update}
                organizationTypes={directory.data.organizationTypes}
                disabled={busy}
              />
            )}
            {current.id === "application" && (
              <>
                {field("reason", "Why would you like to take on this role?", {
                  required: true,
                  type: "textarea",
                  maxLength: 4000,
                })}
                {field("experience", "Relevant experience", {
                  type: "textarea",
                  maxLength: 4000,
                })}
                <DocumentUpload
                  id="expressionOfInterest"
                  label="Expression of interest / appointment letter"
                  required={
                    directory.data?.policies.coordinator_documents_required
                  }
                  file={documents.expressionOfInterest}
                  error={errors.expressionOfInterest}
                  onChange={(file) =>
                    setDocuments((previous) => ({
                      ...previous,
                      expressionOfInterest: file,
                    }))
                  }
                  disabled={busy}
                />
                <DocumentUpload
                  id="pseaCertificate"
                  label="PSEA test certificate"
                  file={documents.pseaCertificate}
                  onChange={(file) =>
                    setDocuments((previous) => ({
                      ...previous,
                      pseaCertificate: file,
                    }))
                  }
                  disabled={busy}
                />
              </>
            )}
          </FieldGroup>
          <div className="mt-7 flex flex-wrap justify-between gap-3">
            {index > 1 ? (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => goToStep(index - 1)}
              >
                <ArrowLeft aria-hidden="true" />
                Previous
              </Button>
            ) : (
              <span />
            )}
            <Button
              type="submit"
              disabled={
                busy ||
                !directory.data ||
                (current.id === "verification" &&
                  directory.data.policies
                    .coordinator_email_verification_required &&
                  !verified)
              }
            >
              {busy
                ? "Please wait…"
                : current.id === "application"
                  ? "Review application"
                  : current.id === "account"
                    ? "Create account"
                    : "Continue"}
              <ArrowRight aria-hidden="true" />
            </Button>
          </div>
        </form>
      )}
      <p className="mt-8 text-center text-xs text-muted-foreground">
        Looking for another way to take part?{" "}
        <Link
          href="/join"
          className="font-medium text-primary-text underline underline-offset-4"
        >
          Explore the Y-VIA roles
        </Link>
      </p>
    </div>
  )
}
