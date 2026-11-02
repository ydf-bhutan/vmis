"use client"

import { apiFieldErrors, focusFormError } from "@/lib/api/form-errors"
import { organizationDraftErrorAliases } from "@/features/organizations/types/details"
import { organizationCertificateErrors } from "@/features/organizations/schemas/organization-details-schema"
import { useEffect, useRef, useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { ArrowLeft, ArrowRight, Info } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Alert, AlertTitle, AlertDescription } from "@/components/ui/alert"
import { Card, CardContent } from "@/components/ui/card"
import { FieldGroup } from "@/components/ui/field"
import { ApplicationProgress } from "@/features/registration/components/application-progress"
import { RegistrationFormSkeleton } from "./registration-form-skeleton"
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
import { validateCoordinatorStep } from "@/features/registration/lib/coordinator-validation"
import { organizationPayload } from "@/features/registration/lib/payloads"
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

import { useQueryClient } from "@tanstack/react-query"
import type {
  ApplicationStep,
  SavedApplicationDraft,
  SavedApplicationFiles,
  SavedCoordinatorFields,
} from "../types/coordinator-application"
const draftFileFields = {
  organizationSupporting: "organization_supporting_file_id",
  expressionOfInterest: "supporting_file_id",
  pseaCertificate: "psea_certificate_file_id",
} as const

export function CoordinatorApplicationForm({
  kind,
}: {
  kind: CoordinatorKind
}) {
  const router = useRouter()
  const queryClient = useQueryClient()
  const [index, setIndex] = useState(0)
  const [draft, setDraft] = useState<CoordinatorDraft>(initialCoordinatorDraft)
  const [errors, setErrors] = useState<ApplicationErrors>({})
  const [requestOrganization, setRequestOrganization] = useState(false)
  const [documents, setDocuments] = useState<ApplicationDocuments>({
    organizationSupporting: null,
    expressionOfInterest: null,
    pseaCertificate: null,
  })
  const [savedFiles, setSavedFiles] = useState<SavedApplicationFiles>({})
  const [review, setReview] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [saved, setSaved] = useState<Application | null>(null)
  const [hasOrganizationRequest, setHasOrganizationRequest] = useState(false)
  const [savedAt, setSavedAt] = useState("")
  const record = useRef<SavedApplicationDraft | null>(null)
  const uploaded = useRef<
    Partial<Record<keyof ApplicationDocuments, { file: File; id: string }>>
  >({})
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
  const steps = applicationSteps(kind)
  const current = steps[index]
  useEffect(() => {
    let cancelled = false
    void (async () => {
      const active = await restore()
      const stored = await registrationRequest<SavedApplicationDraft>(
        `/me/coordinator-application-drafts/${kind}`,
        "POST"
      )
      if (cancelled) return
      record.current = stored
      setDraft({
        ...initialCoordinatorDraft,
        ...accountDraft(active.details),
        ...(stored.version > 1 ? stored.data : {}),
        ...Object.fromEntries(
          Object.entries(accountDraft(active.details)).filter(([key]) =>
            [
              "firstName",
              "middleName",
              "lastName",
              "dateOfBirth",
              "gender",
              "phone",
              "phoneCountry",
              "maritalStatus",
              "qualification",
            ].includes(key)
          )
        ),
        email: active.account.email,
        password: "",
        confirmPassword: "",
      })
      setRequestOrganization(stored.request_organization)
      setHasOrganizationRequest(Boolean(stored.organization_request_id))
      const files: SavedApplicationFiles = {}
      for (const key of Object.keys(
        draftFileFields
      ) as (keyof ApplicationDocuments)[]) {
        const field = draftFileFields[key]
        const id = stored[field]
        if (
          id &&
          (key !== "organizationSupporting" ||
            stored.file_purposes?.[field] ===
              "ORGANIZATION_REGISTRATION_CERTIFICATE")
        )
          files[key] = {
            id,
            name: stored.file_names[field] ?? "Saved document",
          }
      }
      setSavedFiles(files)
      setIndex(
        stored.step === "review"
          ? 2
          : ["details", "scope", "application"].indexOf(stored.step)
      )
      setReview(stored.step === "review")
      if (stored.version > 1) setSavedAt(stored.updated_at)
    })()
      .catch((problem: unknown) => {
        if (!cancelled)
          setRestoreError(
            problem instanceof Error
              ? problem.message
              : "Could not restore your application."
          )
      })
      .finally(() => {
        if (!cancelled) setRestoring(false)
      })
    return () => {
      cancelled = true
    }
  }, [kind, restore, restoreAttempt])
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
    setSavedAt("")
    setErrors((previous) => ({ ...previous, [name]: undefined }))
  }
  function goToStep(next: number) {
    if (pending.current || saved) return
    setErrors({})
    setMessage(null)
    shouldFocus.current = true
    setReview(false)
    setIndex(next)
  }
  function showErrors(next: ApplicationErrors) {
    if (current.id === "scope" && requestOrganization && kind === "cluster")
      Object.assign(
        next,
        organizationCertificateErrors(
          draft.registrationStatus,
          documents.organizationSupporting,
          savedFiles.organizationSupporting
        )
      )
    setErrors(next)
    const first = Object.keys(next)[0]
    if (first)
      document
        .getElementById(
          first === "organizationId"
            ? "organization-search"
            : first === "registrationCertificate"
              ? "organizationSupporting-button"
              : first
        )
        ?.focus()
    return Boolean(first)
  }
  function removeSavedFile(key: keyof ApplicationDocuments) {
    delete uploaded.current[key]
    setSavedFiles((previous) => {
      const next = { ...previous }
      delete next[key]
      return next
    })
    setSavedAt("")
  }
  async function persist(
    step: ApplicationStep | "review",
    organizationRequestId?: string
  ): Promise<SavedApplicationDraft> {
    const current = record.current
    if (!current || !session.account)
      throw new Error("Reload your application before saving.")
    const files = { ...savedFiles }
    for (const key of Object.keys(
      draftFileFields
    ) as (keyof ApplicationDocuments)[]) {
      if (
        key === "organizationSupporting" &&
        (!requestOrganization || draft.registrationStatus !== "REGISTERED")
      ) {
        delete files[key]
        continue
      }
      const file = documents[key]
      if (file) {
        let upload = uploaded.current[key]
        if (!upload || upload.file !== file) {
          upload = {
            file,
            id: await uploadDocument(
              file,
              key === "organizationSupporting"
                ? "ORGANIZATION_REGISTRATION_CERTIFICATE"
                : "COORDINATOR_DOCUMENT",
              session.account.id
            ),
          }
          uploaded.current[key] = upload
        }
        files[key] = { id: upload.id, name: file.name }
      }
    }
    const fields = Object.fromEntries(
      Object.entries(draft).filter(
        ([key]) =>
          !["username", "email", "password", "confirmPassword"].includes(key)
      )
    ) as SavedCoordinatorFields
    const stored = await registrationRequest<SavedApplicationDraft>(
      `/me/coordinator-application-drafts/${current.id}`,
      "PUT",
      {
        version: current.version,
        step,
        data: fields,
        request_organization: requestOrganization,
        organization_logo_file_id: draft.organizationLogoFileId || null,
        organization_request_id:
          organizationRequestId ?? current.organization_request_id,
        ...Object.fromEntries(
          Object.entries(draftFileFields).map(([key, field]) => [
            field,
            files[key as keyof ApplicationDocuments]?.id ?? null,
          ])
        ),
      }
    )
    record.current = stored
    setSavedFiles(files)
    setSavedAt(stored.updated_at)
    await queryClient.invalidateQueries({
      queryKey: ["my-coordinator-drafts", session.account.id],
    })
    return stored
  }
  async function saveAndClose(
    destination = "/dashboard/my-coordinator-applications"
  ) {
    if (pending.current) return
    pending.current = true
    setBusy(true)
    setMessage(null)
    try {
      await persist(review ? "review" : current.id)
      router.push(destination)
    } catch (problem) {
      setMessage(
        problem instanceof Error
          ? problem.message
          : "Could not save your draft. Your entries are still here."
      )
    } finally {
      pending.current = false
      setBusy(false)
    }
  }
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || !directory.data) return
    setMessage(null)
    if (
      current.id === "details" &&
      (!draft.dateOfBirth || !draft.gender || !draft.phone)
    ) {
      setMessage(
        "Complete your date of birth, gender and phone number in your profile before continuing. Use Edit personal details to save this draft and update your details."
      )
      return
    }
    if (
      showErrors(
        validateCoordinatorStep(
          current.id,
          draft,
          kind,
          requestOrganization,
          Boolean(
            documents.organizationSupporting ||
            savedFiles.organizationSupporting
          )
        )
      )
    )
      return
    if (
      current.id === "application" &&
      directory.data.policies.coordinator_documents_required &&
      !documents.expressionOfInterest &&
      !savedFiles.expressionOfInterest
    ) {
      setErrors({
        expressionOfInterest: "Add your supporting letter to continue.",
      })
      return
    }
    pending.current = true
    setBusy(true)
    try {
      const next = index < steps.length - 1 ? steps[index + 1].id : "review"
      await persist(next)
      shouldFocus.current = true
      if (next === "review") setReview(true)
      else setIndex(index + 1)
    } catch (problem) {
      setMessage(
        problem instanceof Error
          ? problem.message
          : "Could not save this step. Your entries are still here."
      )
    } finally {
      pending.current = false
      setBusy(false)
    }
  }
  async function submit() {
    if (pending.current || saved || !session.account || !directory.data) return
    const allErrors = Object.assign(
      {},
      ...(["details", "scope", "application"] as const).map((step) =>
        validateCoordinatorStep(
          step,
          draft,
          kind,
          requestOrganization,
          Boolean(
            documents.organizationSupporting ||
            savedFiles.organizationSupporting
          )
        )
      )
    ) as ApplicationErrors
    if (requestOrganization && kind === "cluster")
      Object.assign(
        allErrors,
        organizationCertificateErrors(
          draft.registrationStatus,
          documents.organizationSupporting,
          savedFiles.organizationSupporting
        )
      )
    if (showErrors(allErrors)) {
      setReview(false)
      setIndex(0)
      return
    }
    if (
      directory.data.policies.coordinator_documents_required &&
      !documents.expressionOfInterest &&
      !savedFiles.expressionOfInterest
    ) {
      setReview(false)
      setIndex(2)
      setErrors({ expressionOfInterest: "Add your supporting letter." })
      return
    }
    pending.current = true
    setBusy(true)
    setMessage(null)
    try {
      let stored = await persist("review")

      let target: Record<string, string>
      if (kind === "dzongkhag")
        target = { administrative_area_id: draft.dzongkhag }
      else if (!requestOrganization)
        target = { organization_id: draft.organizationId }
      else {
        let organizationRequestId = stored.organization_request_id
        if (!organizationRequestId) {
          const submitted: OrganizationRequest = await submitOrganization(
            organizationPayload(
              draft,
              stored.organization_supporting_file_id ?? undefined
            )
          ).catch((error: unknown) => {
            const fields = apiFieldErrors(error, organizationDraftErrorAliases)
            if (Object.keys(fields).length) {
              setErrors(fields)
              setReview(false)
              setIndex(steps.findIndex((step) => step.id === "scope"))
              focusFormError(fields)
            }
            throw error
          })
          organizationRequestId = submitted.id
          setHasOrganizationRequest(true)
          stored = await persist("review", organizationRequestId)
        }
        target = { organization_registration_request_id: organizationRequestId }
      }
      const result = await submitApplication({
        draft_id: stored.id,
        draft_version: stored.version,
        application_type:
          kind === "cluster" ? "ORGANIZATION" : "ADMINISTRATIVE_AREA",
        ...target,
        designation: draft.designation.trim(),
        reason: draft.reason.trim(),
        experience: draft.experience.trim() || null,
        supporting_file_id: stored.supporting_file_id,
        psea_certificate_file_id: stored.psea_certificate_file_id,
      })
      setSaved(result)
      await queryClient.invalidateQueries({
        queryKey: ["my-coordinator-applications", session.account.id],
      })
      await queryClient.invalidateQueries({
        queryKey: ["my-coordinator-drafts", session.account.id],
      })
    } catch (problem) {
      setMessage(
        problem instanceof Error
          ? problem.message
          : "Your application could not be submitted. Your saved draft remains available."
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
  if ((restoring || directory.isPending) && !restoreError)
    return <RegistrationFormSkeleton />
  if (restoreError)
    return (
      <div
        className="w-full space-y-4"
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
              Your Organization / Institution request is reviewed separately
              before this application can be approved.
            </p>
          )}
          <p className="mt-4 text-sm text-muted-foreground">
            You can also participate as a volunteer through this account.
            Complete any missing participation requirements from your dashboard.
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
    <div ref={containerRef} className="w-full min-w-0 scroll-mt-28">
      <p role="status" className="mb-4 text-sm text-muted-foreground">
        {savedAt
          ? "Your last save is complete. Save any further changes before leaving."
          : "Save and continue saves each step. Use Save and close to return later."}
      </p>
      {hasOrganizationRequest && (
        <p className="mb-4 text-sm text-muted-foreground">
          Your organization / institution request has been submitted separately.
          Its saved details will be used for this application.
        </p>
      )}
      <ApplicationProgress
        steps={steps}
        current={index}
        review={review}
        onChange={goToStep}
        disabled={busy}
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
              variant="ghost"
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
            savedDocumentNames={Object.fromEntries(
              Object.entries(savedFiles).map(([key, file]) => [key, file.name])
            )}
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
              variant="ghost"
              disabled={busy}
              onClick={() => void saveAndClose()}
            >
              Save and close
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => goToStep(0)}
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
              Your organization / institution request has been saved. Retrying
              will continue with the same request.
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
            {current.id === "details" && (
              <>
                <p className="text-sm text-muted-foreground">
                  Your personal and contact details come from your profile. Keep
                  them up to date before submitting this application.
                </p>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() =>
                    void saveAndClose(
                      `/dashboard/profile/edit?application=${kind}`
                    )
                  }
                >
                  Edit personal details
                </Button>
                {field("designation", "Current designation / position", {
                  required: true,
                  maxLength: 255,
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
                onLogoChange={(id) => update("organizationLogoFileId", id)}
                onLogoBusyChange={setBusy}
                supportingFile={documents.organizationSupporting}
                onSupportingChange={(file) => {
                  setDocuments((previous) => ({
                    ...previous,
                    organizationSupporting: file,
                  }))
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
                savedSupportingFileName={
                  savedFiles.organizationSupporting?.name
                }
                onRemoveSavedSupporting={() =>
                  removeSavedFile("organizationSupporting")
                }
                disabled={busy || hasOrganizationRequest}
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
                  savedFileName={savedFiles.expressionOfInterest?.name}
                  onRemoveSaved={() => removeSavedFile("expressionOfInterest")}
                  helpText="Your document is saved privately when you save this draft."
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
                  savedFileName={savedFiles.pseaCertificate?.name}
                  onRemoveSaved={() => removeSavedFile("pseaCertificate")}
                  helpText="Your document is saved privately when you save this draft."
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
          <div className="mt-7 flex flex-col-reverse gap-3 sm:flex-row sm:justify-between">
            <div className="flex flex-wrap gap-2">
              {index > 0 && (
                <Button
                  type="button"
                  variant="outline"
                  disabled={busy}
                  onClick={() => goToStep(index - 1)}
                >
                  <ArrowLeft aria-hidden="true" />
                  Previous
                </Button>
              )}
              <Button
                type="button"
                variant="ghost"
                disabled={busy}
                onClick={() => void saveAndClose()}
              >
                Save and close
              </Button>
            </div>
            <Button
              type="submit"
              disabled={busy || !directory.data}
              loading={busy}
            >
              {current.id === "application"
                ? "Save and review"
                : "Save and continue"}
              <ArrowRight aria-hidden="true" />
            </Button>
          </div>
        </form>
      )}
    </div>
  )
}
