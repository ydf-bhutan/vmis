"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { focusFormError } from "@/lib/api/form-errors"
import { organizationCertificateErrors } from "@/features/organizations/schemas/organization-details-schema"
import {
  organizationDraftErrorAliases,
  clearChangedOrganizationErrors,
} from "@/features/organizations/types/details"

import { useEffect, useRef, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, ArrowRight, UserRound } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import {
  AlertDialog,
  AlertDialogPortal,
  AlertDialogBackdrop,
  AlertDialogPopup,
  AlertDialogTitle,
  AlertDialogDescription,
} from "@/components/ui/alert-dialog"
import { CatalogEditorSection as RecordPage } from "@/features/catalog-management/components/catalog-editor-section"
import { managementError } from "@/features/management/lib/workflow"
import { useRefreshAccount } from "@/features/account/hooks/use-account"
import { userQueryKeys } from "@/features/users/api/query-keys"
import {
  useCountryOptions,
  useLocationPath,
} from "@/features/locations/hooks/use-public-locations"
import { uploadDocument } from "@/features/registration/api/registration-api"
import { ApiError } from "@/lib/api/http"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"
import type { RegistrationOptions } from "@/features/registration/types/api"
import { consentRequired } from "@/features/registration/lib/validation"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"
import { OrganizationAddress } from "@/features/organizations/components/organization-address"
import {
  getProfileDraft,
  saveProfileDraft,
  finishProfileDraft,
  getMyPortfolio,
  getOwnConsent,
  type OwnerConsent,
} from "../api"
import {
  initialSetup,
  organizationRequestDraft,
  setupErrors,
  validPhoneCountry,
  type SetupDraft,
  type SetupTab,
  type SetupData,
  type SetupConsent,
  initialConsent,
  setupConsentErrors,
} from "../lib/setup-draft"
import { missingProfileDetails } from "../lib/profile-completion"
import type { Portfolio } from "../types"
import { SetupPersonalFields } from "./setup-personal-fields"
import { SetupOrganizationFields } from "./setup-organization-fields"
import { SetupConsentFields } from "./setup-consent-fields"

function startingTab(data: Portfolio): SetupTab {
  const missing = missingProfileDetails(data)
  return missing.some((item) => item.view !== "organization")
    ? "personal"
    : missing.length
      ? "organization"
      : data.eligibility.volunteer_role &&
          data.eligibility.consent_required &&
          !["PENDING", "VERIFIED"].includes(
            data.eligibility.consent_status ?? ""
          )
        ? "consent"
        : "review"
}
function hydrate(
  value: SetupData,
  current: OwnerConsent | null = null
): SetupData & { consent: SetupConsent } {
  return {
    consent: {
      ...initialConsent(current),
      ...value.consent,
      guardianPhoneCountry: validPhoneCountry(
        value.consent?.guardianPhoneCountry ??
          initialConsent(current).guardianPhoneCountry
      ),
    },
    personal: {
      ...value.personal,
      cid: value.personal.cid ?? "",
      nationalityCountryId: value.personal.nationalityCountryId ?? "",
      cidStatus: value.personal.cidStatus ?? "",
      phoneCountry: validPhoneCountry(value.personal.phoneCountry),
    },
    organization: {
      ...value.organization,
      organizationPhoneCountry: validPhoneCountry(
        value.organization.organizationPhoneCountry
      ),
    },
  }
}
function fingerprint(
  data: SetupData,
  requestId: string | null,
  fileId: string | null,
  consentFileId: string | null = null
) {
  return JSON.stringify({ data, requestId, fileId, consentFileId })
}

export function ProfileCompletionWizard({
  data,
  joinVolunteer = false,
  onClose,
}: {
  data: Portfolio
  joinVolunteer?: boolean
  onClose: () => void
}) {
  const query = useQuery({
    queryKey: [...userQueryKeys.all, "profile-setup-draft", data.account.id],
    queryFn: ({ signal }) => getProfileDraft(signal),
    retry: false,
    refetchOnMount: "always",
  })
  const consent = useQuery({
    queryKey: ["owner-consent", data.account.id],
    queryFn: ({ signal }) =>
      data.eligibility.volunteer_role ||
      joinVolunteer ||
      data.eligibility.application_status === "PENDING"
        ? getOwnConsent(signal)
        : Promise.resolve(null),
    retry: false,
    refetchOnMount: "always",
  })
  const [loaded, setLoaded] = useState<{
    draft: SetupDraft | null
    consent: OwnerConsent | null
  } | null>(null)
  // Capture the first fresh snapshot; later refetches must retain local edits.
  if (
    !loaded &&
    query.isFetchedAfterMount &&
    query.isSuccess &&
    consent.isFetchedAfterMount &&
    consent.isSuccess
  ) {
    setLoaded({ draft: query.data, consent: consent.data })
  }
  if (
    !loaded &&
    ((query.isError && !query.isFetching) ||
      (consent.isError && !consent.isFetching))
  )
    return (
      <div role="alert" className="space-y-3">
        <p>Your saved progress could not be loaded.</p>
        <Button
          onClick={() => {
            void query.refetch()
            void consent.refetch()
          }}
        >
          Try again
        </Button>
      </div>
    )
  if (!loaded) return <p role="status">Loading your saved progress…</p>
  return (
    <SetupEditor
      key={data.account.id}
      data={data}
      initial={loaded.draft}
      initialConsentRecord={loaded.consent}
      joinVolunteer={joinVolunteer}
      onClose={onClose}
    />
  )
}

function SetupEditor({
  data,
  initial,
  initialConsentRecord,
  joinVolunteer,
  onClose,
}: {
  data: Portfolio
  initial: SetupDraft | null
  initialConsentRecord: OwnerConsent | null
  joinVolunteer: boolean
  onClose: () => void
}) {
  const [account, setAccount] = useState(data)
  const [currentConsent, setCurrentConsent] = useState(initialConsentRecord)
  const enrolled = account.eligibility.volunteer_role
  const volunteer =
    enrolled ||
    joinVolunteer ||
    account.eligibility.application_status === "PENDING"
  const policy = useQuery({
    queryKey: ["registration", "consent-policy"],
    queryFn: async ({ signal }) =>
      (
        await apiRequest<ApiResponse<RegistrationOptions>>(
          "/api/v1/onboarding/options",
          { signal }
        )
      ).data,
    enabled: volunteer,
    staleTime: 60_000,
  })
  const cache = useQueryClient()
  const [form, setForm] = useState(() => {
    const saved = initial?.data ?? initialSetup(data)
    const organization = saved.organization
    const reconciled =
      data.membership &&
      ["existing", "independent"].includes(organization.mode) &&
      !organization.organizationId
        ? {
            ...saved,
            organization: {
              ...organization,
              mode: "existing" as const,
              organizationId: data.membership.organization_id,
              organizationName: data.membership.organization_name,
            },
          }
        : saved
    return hydrate(reconciled, initialConsentRecord)
  })
  const needsConsent =
    volunteer &&
    (policy.data?.consent_policy
      ? consentRequired(policy.data, form.personal.dateOfBirth)
      : account.eligibility.consent_required === true)
  const countries = useCountryOptions()
  const location = useLocationPath(form.personal.locationId)
  const country =
    countries.data?.find((item) => item.id === form.personal.country) ??
    (account.country?.id === form.personal.country ? account.country : null)
  const address = [
    country?.name,
    ...(
      location.data?.locations ??
      (account.profile?.location_id === form.personal.locationId
        ? account.location_path
        : [])
    ).map((item) => item.name),
    !country?.is_bhutan ? form.personal.address : null,
  ]
    .filter(Boolean)
    .join(" / ")
  const [tab, setTab] = useState<SetupTab>(() => {
    const initialTab = initial?.step ?? startingTab(data)
    return !volunteer && initialTab === "consent" ? "review" : initialTab
  })
  const steps: { id: SetupTab; label: string }[] = [
    { id: "personal", label: "Personal details" },
    { id: "organization", label: "Organization / Institution" },
    ...(volunteer ? [{ id: "consent" as const, label: "Consent" }] : []),
    { id: "review", label: "Review" },
  ]
  const stepIndex = Math.max(
    0,
    steps.findIndex((step) => step.id === tab)
  )
  const [version, setVersion] = useState(initial?.version ?? 0)
  const [requestId, setRequestId] = useState(
    initial?.organization_request_id ??
      data.organization_setup?.pending_request_id ??
      null
  )
  const [fileId, setFileId] = useState(
    initial?.supporting_file_purpose === "ORGANIZATION_REGISTRATION_CERTIFICATE"
      ? initial.supporting_file_id
      : null
  )
  const [fileName, setFileName] = useState(
    initial?.supporting_file_purpose === "ORGANIZATION_REGISTRATION_CERTIFICATE"
      ? (initial.supporting_file_name ?? "")
      : ""
  )
  const [consentFileId, setConsentFileId] = useState(
    initial?.consent_file_id ?? null
  )
  const [consentFileName, setConsentFileName] = useState(
    initial?.consent_file_name ?? ""
  )
  const [consentFile, setConsentFile] = useState<File | null>(null)
  const [logoBusy, setLogoBusy] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [baseline, setBaseline] = useState(() =>
    fingerprint(
      hydrate(initial?.data ?? initialSetup(data), initialConsentRecord),
      initial?.organization_request_id ??
        data.organization_setup?.pending_request_id ??
        null,
      initial?.supporting_file_purpose ===
        "ORGANIZATION_REGISTRATION_CERTIFICATE"
        ? initial.supporting_file_id
        : null,
      initial?.consent_file_id ?? null
    )
  )
  const [errors, setErrors] = useState<{
    personal: Record<string, string>
    organization: Record<string, string>
    consent: Record<string, string>
  }>({ personal: {}, organization: {}, consent: {} })
  const [confirm, setConfirm] = useState<"leave" | "reload" | null>(null)
  const [recoveryError, setRecoveryError] = useState("")
  const [recovering, setRecovering] = useState(false)
  const lock = useRef(false)
  const refresh = useRefreshAccount()
  const dirty =
    Boolean(file || consentFile) ||
    fingerprint(form, requestId, fileId, consentFileId) !== baseline
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = ""
    }
    window.addEventListener("beforeunload", warn)
    return () => window.removeEventListener("beforeunload", warn)
  }, [dirty])
  const mutation = useMutation({
    mutationFn: async (operation: {
      target: SetupTab
      close: boolean
      finish: boolean
      snapshot: SetupData
    }) => {
      const uploaded =
        file &&
        operation.snapshot.organization.mode === "request" &&
        operation.snapshot.organization.registrationStatus === "REGISTERED"
          ? await uploadDocument(
              file,
              "ORGANIZATION_REGISTRATION_CERTIFICATE",
              data.account.id
            )
          : fileId
      const saved = await saveProfileDraft({
        version,
        ...(joinVolunteer && { join_volunteer: true }),
        step: operation.target,
        data: operation.snapshot,
        organization_request_id:
          operation.snapshot.organization.mode === "pending" ? requestId : null,
        organization_logo_file_id:
          operation.snapshot.organization.mode === "request"
            ? operation.snapshot.organization.organizationLogoFileId || null
            : null,
        supporting_file_id:
          operation.snapshot.organization.mode === "request" &&
          operation.snapshot.organization.registrationStatus === "REGISTERED"
            ? uploaded
            : null,
        consent_file_id: consentFile
          ? await uploadDocument(
              consentFile,
              "GUARDIAN_CONSENT",
              data.account.id
            )
          : consentFileId,
      })
      // Keep the new version if final validation fails, so a corrected retry can save.
      setVersion(saved.version)
      cache.setQueryData(
        [...userQueryKeys.all, "profile-setup-draft", data.account.id],
        saved
      )
      setFileId(saved.supporting_file_id)
      setFileName(saved.supporting_file_name ?? "")
      setRequestId(saved.organization_request_id)
      setConsentFileId(saved.consent_file_id ?? null)
      setConsentFileName(saved.consent_file_name ?? "")
      setConsentFile(null)
      setFile(null)
      setForm(hydrate(saved.data, currentConsent))
      setBaseline(
        fingerprint(
          hydrate(saved.data, currentConsent),
          saved.organization_request_id,
          saved.supporting_file_id,
          saved.consent_file_id ?? null
        )
      )
      if (operation.finish)
        await finishProfileDraft(saved.version, joinVolunteer)
      return { saved, operation }
    },
    onSuccess: async ({ saved, operation }) => {
      toast.success(
        operation.finish
          ? joinVolunteer
            ? "Your volunteer application has been submitted for review."
            : "Your profile is complete."
          : "Your progress has been saved."
      )
      if (operation.finish) {
        await cache.invalidateQueries({
          queryKey: ["owner-consent", data.account.id],
        })
        await refresh()
        onClose()
      } else if (operation.close) onClose()
      else setTab(saved.step)
    },
    onError: (error) => {
      if (!(error instanceof ApiError)) return
      const next = {
        personal: {},
        organization: {},
        consent: {},
      } as typeof errors
      const personalAliases: Record<string, string> = {
        nationality_country_id: "nationality",
        cid_status: "cidStatus",
        first_name: "firstName",
        middle_name: "middleName",
        last_name: "lastName",
        date_of_birth: "dateOfBirth",
        country_id: "country",
        location_id: "locationId",
        marital_status: "maritalStatus",
      }
      const consentAliases: Record<string, string> = {
        guardian_name: "guardianName",
        guardian_phone: "guardianPhone",
        guardian_email: "guardianEmail",
        guardian_relationship: "guardianRelationship",
        document_file_id: "consent",
      }
      for (const issue of error.validationErrors) {
        const key = String(issue.loc.at(-1))
        const section = issue.loc.includes("personal")
          ? "personal"
          : issue.loc.includes("consent")
            ? "consent"
            : "organization"
        const aliases =
          section === "personal"
            ? personalAliases
            : section === "consent"
              ? consentAliases
              : organizationDraftErrorAliases
        next[section][aliases[key] ?? key] ??= issue.msg.replace(
          /^Value error, /,
          ""
        )
      }
      const first = (["personal", "organization", "consent"] as const).find(
        (section) => Object.keys(next[section]).length
      )
      if (first) {
        setErrors(next)
        setTab(first)
        focusFormError(next[first])
      }
    },
    onSettled: () => {
      lock.current = false
    },
  })
  const busy = mutation.isPending || recovering || logoBusy
  function run(target: SetupTab, close = false, finish = false) {
    if (lock.current || busy) return
    if (finish) {
      const core = setupErrors(
        form,
        account.organization_setup?.required === false,
        requestId
      )
      const next = {
        ...core,
        consent: setupConsentErrors(
          form.consent,
          needsConsent,
          currentConsent,
          Boolean(consentFile || consentFileId)
        ),
      }
      if (form.organization.mode === "request")
        Object.assign(
          next.organization,
          organizationCertificateErrors(
            form.organization.registrationStatus,
            file,
            fileId
          )
        )
      if (volunteer && !policy.isSuccess)
        next.consent.policy =
          "Consent requirements could not be loaded. Try again before finishing."
      setErrors(next)
      if (
        Object.keys(next.personal).length ||
        Object.keys(next.organization).length ||
        Object.keys(next.consent).length
      ) {
        focusFormError({
          ...next.personal,
          ...next.organization,
          ...next.consent,
        })
        setTab(
          Object.keys(next.personal).length
            ? "personal"
            : Object.keys(next.organization).length
              ? "organization"
              : "consent"
        )
        return
      }
    }
    lock.current = true
    mutation.mutate({ target, close, finish, snapshot: form })
  }
  function close() {
    if (!busy) {
      if (dirty) setConfirm("leave")
      else onClose()
    }
  }
  async function recover() {
    if (busy) return
    setRecovering(true)
    setRecoveryError("")
    setConfirm(null)
    try {
      const [draft, latest, latestConsent] = await Promise.all([
        getProfileDraft(),
        getMyPortfolio(),
        volunteer ? getOwnConsent() : Promise.resolve(null),
      ])
      if (latest.account.id !== data.account.id)
        throw new Error("Your signed-in account changed. Reload your profile.")
      const next = hydrate(draft?.data ?? initialSetup(latest), latestConsent)
      // Explicit reload accepts the latest consent snapshot while retaining saved guardian entries.
      next.consent.currentConsentId = latestConsent?.id ?? null
      next.consent.currentConsentUpdatedAt = latestConsent?.updated_at ?? null
      setCurrentConsent(latestConsent)
      const request =
        draft?.organization_request_id ??
        latest.organization_setup?.pending_request_id ??
        null
      setAccount(latest)
      setForm(next)
      setTab(draft?.step ?? startingTab(latest))
      setVersion(draft?.version ?? 0)
      setRequestId(request)
      setFileId(
        draft?.supporting_file_purpose ===
          "ORGANIZATION_REGISTRATION_CERTIFICATE"
          ? draft.supporting_file_id
          : null
      )
      setFileName(
        draft?.supporting_file_purpose ===
          "ORGANIZATION_REGISTRATION_CERTIFICATE"
          ? (draft.supporting_file_name ?? "")
          : ""
      )
      setFile(null)
      setConsentFileId(draft?.consent_file_id ?? null)
      setConsentFileName(draft?.consent_file_name ?? "")
      setConsentFile(null)
      setBaseline(
        fingerprint(
          next,
          request,
          draft?.supporting_file_purpose ===
            "ORGANIZATION_REGISTRATION_CERTIFICATE"
            ? draft.supporting_file_id
            : null,
          draft?.consent_file_id ?? null
        )
      )
      setErrors({ personal: {}, organization: {}, consent: {} })
      mutation.reset()
    } catch (error) {
      setRecoveryError(managementError(error))
    } finally {
      setRecovering(false)
    }
  }
  const previewErrors = setupErrors(
    form,
    account.organization_setup?.required === false,
    requestId
  )
  const complete =
    !Object.keys(previewErrors.personal).length &&
    !Object.keys(previewErrors.organization).length &&
    !Object.keys(
      setupConsentErrors(
        form.consent,
        needsConsent,
        currentConsent,
        Boolean(consentFile || consentFileId)
      )
    ).length
  return (
    <>
      <RecordPage
        title={joinVolunteer ? "Join as a volunteer" : "Complete your profile"}
        icon={UserRound}
        description="Complete each step and review your details. You can save your progress and return later."
        onClose={close}
        pending={busy}
      >
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault()
            run(tab)
          }}
          className="space-y-5"
        >
          <nav
            aria-label="Profile completion progress"
            className="@container rounded-lg border bg-card px-4 py-5 sm:px-6"
          >
            <ol className="flex">
              {steps.map((step, index) => (
                <li
                  key={step.id}
                  className="flex min-w-0 flex-1 items-start @md:flex-[1_1_auto] @md:items-center @md:last:flex-none"
                >
                  <Button
                    type="button"
                    variant="ghost"
                    disabled={busy}
                    aria-label={step.label}
                    aria-current={index === stepIndex ? "step" : undefined}
                    onClick={() => setTab(step.id)}
                    className="h-auto min-w-0 flex-1 flex-col gap-2 px-1 py-1 text-center @md:flex-none @md:flex-row @md:gap-2.5 @md:text-left"
                  >
                    <span
                      aria-hidden="true"
                      className={`grid size-6 shrink-0 place-items-center rounded-full text-xs font-semibold ${index <= stepIndex ? "bg-primary-button text-primary-button-foreground" : "bg-muted text-muted-foreground"}`}
                    >
                      {index + 1}
                    </span>
                    <span
                      className={`text-xs leading-snug @md:text-sm @md:whitespace-nowrap ${index <= stepIndex ? "font-semibold text-primary-text" : "font-medium text-muted-foreground"}`}
                    >
                      <span className="sr-only">Step {index + 1}: </span>
                      {step.label}
                    </span>
                  </Button>
                  {index < steps.length - 1 && (
                    <span
                      aria-hidden="true"
                      className={`mx-4 hidden h-px min-w-0 flex-1 @md:block @lg:mx-6 ${index < stepIndex ? "bg-primary-button" : "bg-border"}`}
                    />
                  )}
                </li>
              ))}
            </ol>
          </nav>
          <div hidden={tab !== "personal"} className="pt-4">
            <SetupPersonalFields
              value={form.personal}
              onChange={(update) => {
                setForm((current) => ({
                  ...current,
                  personal: update(current.personal),
                }))
                setErrors((current) => ({ ...current, personal: {} }))
              }}
              errors={errors.personal}
              disabled={busy}
              data={account}
            />
          </div>
          <div
            role="region"
            aria-label="Organization / Institution step"
            hidden={tab !== "organization"}
            className="pt-4"
          >
            <SetupOrganizationFields
              value={form.organization}
              onChange={(update) => {
                setForm((current) => ({
                  ...current,
                  organization: update(current.organization),
                }))
                setErrors((current) => ({
                  ...current,
                  organization: clearChangedOrganizationErrors(
                    current.organization,
                    organizationRequestDraft(form.organization),
                    organizationRequestDraft(update(form.organization))
                  ),
                }))
              }}
              errors={errors.organization}
              disabled={busy}
              data={account}
              file={file}
              fileName={fileName || undefined}
              onLogoBusyChange={setLogoBusy}
              onFileChange={(file) => {
                setFile(file)
                setErrors((current) => ({
                  ...current,
                  organization: {
                    ...current.organization,
                    registrationCertificate: "",
                  },
                }))
              }}
              onFileRemove={() => {
                setFile(null)
                setFileId(null)
                setFileName("")
              }}
            />
          </div>
          <div hidden={tab !== "consent"} className="space-y-5 pt-4">
            {volunteer && policy.isPending && (
              <p role="status" className="text-sm text-muted-foreground">
                Checking consent requirements…
              </p>
            )}
            {volunteer && policy.isError && (
              <div role="alert" className="space-y-2 text-sm text-destructive">
                <p>Consent requirements could not be loaded.</p>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => void policy.refetch()}
                  disabled={busy}
                >
                  Try again
                </Button>
              </div>
            )}
            {errors.consent.policy && (
              <p role="alert" className="text-sm text-destructive">
                {errors.consent.policy}
              </p>
            )}
            <SetupConsentFields
              value={form.consent}
              onChange={(update) => {
                setForm((previous) => ({
                  ...previous,
                  consent:
                    typeof update === "function"
                      ? update(previous.consent)
                      : update,
                }))
                setErrors((previous) => ({ ...previous, consent: {} }))
              }}
              current={currentConsent}
              required={needsConsent}
              volunteer={volunteer}
              canUpload={account.account.permissions.includes("files.upload")}
              disabled={busy}
              file={consentFile}
              fileName={consentFileName}
              onFileChange={setConsentFile}
              onRemoveSaved={() => {
                setConsentFile(null)
                setConsentFileId(null)
                setConsentFileName("")
              }}
              errors={errors.consent}
            />
          </div>
          <div
            role="region"
            aria-label="Review step"
            hidden={tab !== "review"}
            className="space-y-6 pt-4"
          >
            <h2 className="font-semibold">Review your profile</h2>
            {!complete && (
              <p className="text-sm text-muted-foreground">
                Some required details are still missing. You can save this draft
                now and finish later.
              </p>
            )}
            <section className="space-y-3">
              <h3 className="font-medium">Personal details</h3>
              <dl className="grid gap-4 sm:grid-cols-2">
                {Object.entries({
                  Name: [
                    form.personal.firstName,
                    form.personal.middleName,
                    form.personal.lastName,
                  ]
                    .filter(Boolean)
                    .join(" "),
                  "Date of birth": form.personal.dateOfBirth,
                  "CID number": form.personal.cid,
                  Gender: form.personal.gender,
                  "Contact number": form.personal.phone,
                  "Highest qualification":
                    form.personal.highestQualificationName,
                  "Current address":
                    address ||
                    (form.personal.country
                      ? "Address details unavailable"
                      : ""),
                }).map(([label, value]) => (
                  <div key={label} className="min-w-0">
                    <dt className="text-sm text-muted-foreground">{label}</dt>
                    <dd className="mt-1 text-sm [overflow-wrap:anywhere]">
                      {value || "Not provided"}
                    </dd>
                  </div>
                ))}
              </dl>
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => setTab("personal")}
              >
                Change personal details
              </Button>
            </section>
            <section className="space-y-3 border-t pt-5">
              <h3 className="font-medium">Organization / Institution</h3>
              {form.organization.mode === "request" && (
                <>
                  {form.organization.organizationLogoFileId && (
                    <OrganizationLogo
                      fileId={form.organization.organizationLogoFileId}
                    />
                  )}
                  <OrganizationAddress
                    countryId={form.organization.requestLocation?.country}
                    locationId={
                      form.organization.requestLocation?.chiwog ||
                      form.organization.requestLocation?.gewog ||
                      form.organization.requestLocation?.dzongkhag
                    }
                  />
                </>
              )}
              <p className="[overflow-wrap:anywhere]">
                {form.organization.mode === "independent" ||
                (form.organization.mode === "existing" &&
                  !form.organization.organizationId)
                  ? "No organization / institution affiliation"
                  : form.organization.organizationName || "Not selected"}
              </p>
              {form.organization.mode === "pending" && (
                <StatusBadge>Pending review</StatusBadge>
              )}
              <p className="text-sm text-muted-foreground">
                {form.organization.mode === "independent" ||
                (form.organization.mode === "existing" &&
                  !form.organization.organizationId)
                  ? "No affiliation request will be submitted."
                  : "Affiliation and Organization / Institution requests follow the current review policy."}
              </p>
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => setTab("organization")}
              >
                Change Organization / Institution
              </Button>
            </section>
            {volunteer && (
              <section className="space-y-3 border-t pt-5">
                <h3 className="font-medium">Guardian consent</h3>
                <p className="text-sm text-muted-foreground">
                  {currentConsent?.status === "PENDING"
                    ? "Your submitted consent is awaiting review and will be retained."
                    : currentConsent?.status === "VERIFIED"
                      ? "Your verified consent will be retained."
                      : !needsConsent
                        ? "Not required under the current policy."
                        : `Guardian: ${form.consent.guardianName || "Not provided"}. Document: ${consentFile?.name || consentFileName || (currentConsent?.status === "REVISION_REQUIRED" ? "Keep submitted consent" : "Not provided")}.`}
                </p>
                {needsConsent &&
                  !["PENDING", "VERIFIED"].includes(
                    currentConsent?.status ?? ""
                  ) && (
                    <p className="text-sm text-muted-foreground">
                      We will send your consent for review when you submit.
                    </p>
                  )}
                <Button
                  type="button"
                  variant="outline"
                  disabled={busy}
                  onClick={() => setTab("consent")}
                >
                  Review consent details
                </Button>
              </section>
            )}
          </div>
          <p
            role="status"
            aria-live="polite"
            className="text-xs text-muted-foreground"
          >
            {busy
              ? "Saving…"
              : dirty
                ? "Unsaved changes"
                : version
                  ? "Progress saved"
                  : "No saved draft yet"}
          </p>
          {(mutation.isError || recoveryError) && (
            <div role="alert" className="space-y-2 text-sm text-destructive">
              <p>{recoveryError || managementError(mutation.error)}</p>
              {mutation.error instanceof ApiError &&
                mutation.error.status === 409 && (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={busy}
                    onClick={() => setConfirm("reload")}
                  >
                    Reload saved draft
                  </Button>
                )}
            </div>
          )}
          <div className="flex flex-wrap justify-end gap-3 border-t pt-5">
            <Button
              type="button"
              variant="ghost"
              disabled={busy}
              onClick={close}
            >
              Cancel
            </Button>
            {stepIndex > 0 && (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => setTab(steps[stepIndex - 1].id)}
              >
                <ArrowLeft /> Previous
              </Button>
            )}
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => run(tab)}
            >
              Save progress
            </Button>
            {tab !== "review" && (
              <Button
                type="button"
                disabled={busy}
                onClick={() => run(steps[stepIndex + 1].id)}
              >
                Next <ArrowRight />
              </Button>
            )}
            {tab === "review" && (
              <Button
                type="button"
                disabled={busy}
                onClick={() => run("review", false, true)}
              >
                {joinVolunteer ? "Submit application" : "Finish profile"}
              </Button>
            )}
          </div>
        </form>
      </RecordPage>
      <AlertDialog
        open={Boolean(confirm)}
        onOpenChange={(open) => {
          if (!open) setConfirm(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              {confirm === "leave"
                ? "Leave without saving?"
                : "Reload the saved draft?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {confirm === "leave"
                ? "Changes since your last save will be lost. Your saved progress will remain available."
                : "Your unsaved entries will be replaced by the latest saved draft."}
            </AlertDialogDescription>
            <div className="flex flex-wrap justify-end gap-3">
              <Button variant="outline" onClick={() => setConfirm(null)}>
                Keep editing
              </Button>
              {confirm === "leave" && (
                <Button
                  onClick={() => {
                    setConfirm(null)
                    run(tab, true)
                  }}
                >
                  Save and close
                </Button>
              )}
              <Button
                variant="destructive"
                onClick={() => {
                  if (confirm === "leave") onClose()
                  else void recover()
                }}
              >
                {confirm === "leave" ? "Leave without saving" : "Reload draft"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </>
  )
}
