"use client"
import { StatusBadge } from "@/components/ui/status-badge"
import { apiFieldErrors, focusFormError } from "@/lib/api/form-errors"
import { organizationCertificateErrors } from "@/features/organizations/schemas/organization-details-schema"
import {
  organizationDraftErrorAliases,
  clearChangedOrganizationErrors,
} from "@/features/organizations/types/details"
import { OrganizationProfileDetails } from "@/features/organizations/components/organization-profile-details"

import { organizationDetailsDraft } from "@/features/organizations/types/details"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useEffect, useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { Building2, ArrowLeft } from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import {
  AlertDialog,
  AlertDialogPortal,
  AlertDialogBackdrop,
  AlertDialogPopup,
  AlertDialogTitle,
  AlertDialogDescription,
} from "@/components/ui/alert-dialog"
import { QueryState } from "@/features/locations/components/management-controls"
import {
  useCountry,
  useCountryLocationTypes,
  useLocationPath,
} from "@/features/locations/hooks/use-public-locations"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { OrganizationAddress } from "@/features/organizations/components/organization-address"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"
import {
  DocumentAction,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import {
  managementError,
  workflowLabel,
} from "@/features/management/lib/workflow"
import { usePortfolio } from "@/features/portfolios/hooks"
import { saveProfileOrganization } from "@/features/portfolios/api"
import { SetupOrganizationFields } from "@/features/portfolios/components/setup-organization-fields"
import {
  initialSetup,
  organizationRequestDraft,
  type SetupOrganization,
} from "@/features/portfolios/lib/setup-draft"
import type { Portfolio } from "@/features/portfolios/types"
import type { ProfileApplication } from "@/features/portfolios/lib/profile-paths"
import { organizationPayload } from "@/features/registration/lib/payloads"
import { validateOrganization } from "@/features/registration/lib/validation"
import { countryForPhone } from "@/features/registration/lib/phone"
import {
  BHUTAN_JURISDICTION_TYPES,
  BHUTAN_SUBDIVISION_TYPES,
} from "@/features/registration/lib/bhutan-areas"
import {
  uploadDocument,
  setRegistrationOwner,
} from "@/features/registration/api/registration-api"
import type { OrganizationRequest } from "@/features/organization-requests/types/organization-request"
import {
  myOrganizationRequest,
  organizationOwnerKey,
  organizationRequestAction,
  editOrganizationRequest,
  organizationDate,
} from "../api/owner-api"
import { useRefreshOwnOrganizations } from "../hooks/use-refresh-own-organizations"
import { OwnerReviewHistory } from "../components/owner-review-history"

export function OwnOrganizationRequestPage({
  id,
  application,
}: {
  id: string
  application?: ProfileApplication
}) {
  const profile = usePortfolio()
  const router = useRouter()
  const owner = profile.data?.account.id ?? ""
  const query = useQuery({
    queryKey: [...organizationOwnerKey(owner), "request", id],
    queryFn: ({ signal }) => myOrganizationRequest(id, signal),
    enabled: Boolean(owner),
    refetchInterval: 30_000,
  })
  const [editing, setEditing] = useState(false)
  const [cancel, setCancel] = useState(false)
  const [joining, setJoining] = useState(false)
  const refresh = useRefreshOwnOrganizations(owner)
  const editable =
    profile.data?.account.permissions.includes("profile.update") ?? false
  const mutation = useMutation({
    mutationFn: async (input: {
      action: "cancel" | "join"
      message?: string
    }) => {
      if (input.action === "cancel")
        await organizationRequestAction(id, "cancel")
      else
        await saveProfileOrganization(
          query.data!.approved_organization_id!,
          input.message
        )
    },
    onSuccess: async (_, { action }) => {
      setCancel(false)
      setJoining(false)
      toast.success(
        action === "join"
          ? "Your affiliation has been submitted. View its status in Memberships."
          : "Organization / Institution request cancelled."
      )
      await refresh()
      if (action === "join")
        router.push(
          `/dashboard/my-organizations${application ? `?application=${application}` : ""}`
        )
    },
  })
  const row = query.data
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 space-y-6 p-5 sm:p-7 lg:p-8">
      {editing && row && profile.data ? (
        <RevisionLoader
          row={row}
          data={profile.data}
          onClose={() => setEditing(false)}
          onSaved={async () => {
            setEditing(false)
            await refresh()
          }}
        />
      ) : (
        <>
          <Button
            variant="outline"
            nativeButton={false}
            role="link"
            render={
              <Link
                href={`/dashboard/my-organizations?tab=requests${application ? `&application=${application}` : ""}`}
              />
            }
          >
            <ArrowLeft />
            My Organizations / Institutions
          </Button>
          <PageTitle icon={Building2}>
            Organization / Institution request
          </PageTitle>
          <QueryState
            loading={profile.isPending || query.isPending}
            error={profile.error ?? query.error}
            retry={() => {
              void profile.refetch()
              void query.refetch()
            }}
          >
            {row && (
              <div className="space-y-6">
                <header className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <h2 className="min-w-0 flex-1 font-semibold [overflow-wrap:anywhere]">
                    {row.organization_name}
                  </h2>
                  <StatusBadge>
                    {row.status === "REVISION_REQUIRED"
                      ? "Changes requested"
                      : workflowLabel(row.status)}
                  </StatusBadge>
                </header>
                <p className="text-sm text-muted-foreground">
                  Submitted {organizationDate(row.submitted_at)}
                  {row.reviewed_at
                    ? ` · Reviewed ${organizationDate(row.reviewed_at)}`
                    : ""}
                </p>
                {row.review_comment && (
                  <section className="space-y-2 border-l-2 border-primary/40 pl-4">
                    <h2 className="font-medium">Review feedback</h2>
                    <p className="text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
                      {row.review_comment}
                    </p>
                  </section>
                )}
                {row.status === "PENDING" && (
                  <p className="text-sm text-muted-foreground">
                    Your request was sent and is awaiting review. You can return
                    here for updates.
                  </p>
                )}
                {row.status === "REVISION_REQUIRED" && (
                  <p className="text-sm text-muted-foreground">
                    Update the requested details, then resubmit this request for
                    review.
                  </p>
                )}
                {row.status === "APPROVED" && (
                  <p className="text-sm text-muted-foreground">
                    The organization / institution has been added to the
                    directory. Request to join it to create your affiliation.
                  </p>
                )}
                {row.logo_file_id && (
                  <OrganizationLogo
                    fileId={row.logo_file_id}
                    path={`/api/v1/organization-registration-requests/${id}/logo-url`}
                  />
                )}
                <div className="space-y-1 text-sm">
                  <p className="text-muted-foreground">
                    Organization / Institution address
                  </p>
                  <OrganizationAddress
                    countryId={row.country_id}
                    locationId={row.location_id}
                  />
                </div>
                <dl className="grid gap-4 text-sm sm:grid-cols-2">
                  {[
                    ["Contact email", row.email],
                    ["Contact number", row.phone],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <dt className="text-muted-foreground">{label}</dt>
                      <dd className="mt-1 [overflow-wrap:anywhere]">
                        {value || "Not provided"}
                      </dd>
                    </div>
                  ))}
                </dl>
                <OrganizationProfileDetails
                  details={row}
                  certificatePath={`/api/v1/organization-registration-requests/${id}/registration-certificate-url`}
                />
                {row.supporting_file_id && (
                  <DocumentAction
                    metadataSurface="plain"
                    fileId={row.supporting_file_id}
                    path={`/api/v1/organization-registration-requests/${id}/supporting-document-url`}
                    label="View previous supporting document"
                  />
                )}
                {mutation.isError && (
                  <p role="alert" className="text-sm text-destructive">
                    {managementError(mutation.error)}
                  </p>
                )}
                {editable && (
                  <div className="flex flex-wrap gap-3">
                    {row.status === "REVISION_REQUIRED" && (
                      <Button
                        disabled={mutation.isPending}
                        onClick={() => setEditing(true)}
                      >
                        Edit and resubmit
                      </Button>
                    )}
                    {row.status === "APPROVED" &&
                      row.approved_organization_id && (
                        <Button
                          disabled={mutation.isPending}
                          onClick={() => setJoining(true)}
                        >
                          {mutation.isPending
                            ? "Submitting…"
                            : "Request to join"}
                        </Button>
                      )}
                    {["PENDING", "REVISION_REQUIRED"].includes(row.status) && (
                      <Button
                        variant="ghost"
                        disabled={mutation.isPending}
                        onClick={() => {
                          mutation.reset()
                          setCancel(true)
                        }}
                      >
                        Cancel request
                      </Button>
                    )}
                  </div>
                )}
                <OwnerReviewHistory actions={row.actions ?? []} />
              </div>
            )}
          </QueryState>
        </>
      )}
      <AlertDialog
        open={cancel}
        onOpenChange={(open) => {
          if (!mutation.isPending) setCancel(open)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              Cancel this Organization / Institution request?
            </AlertDialogTitle>
            <AlertDialogDescription>
              The request and its review history will be retained. You can send
              a new request later.
            </AlertDialogDescription>
            {mutation.isError && (
              <p role="alert" className="text-sm text-destructive">
                {managementError(mutation.error)}
              </p>
            )}
            <div className="flex flex-wrap justify-end gap-3">
              <Button
                variant="outline"
                disabled={mutation.isPending}
                onClick={() => setCancel(false)}
              >
                Keep request
              </Button>
              <Button
                variant="destructive"
                disabled={mutation.isPending}
                onClick={() => mutation.mutate({ action: "cancel" })}
              >
                {mutation.isPending ? "Cancelling…" : "Cancel request"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
      {joining && row?.approved_organization_id && (
        <ReviewConfirmation
          richText
          title="Request to join"
          description={`Introduce yourself to ${row.organization_name}. If the request needs review, the reviewer will see your message.`}
          confirmLabel="Send join request"
          commentLabel="Message to the reviewer (optional)"
          commentPlaceholder="Introduce yourself and share why you would like to join…"
          pending={mutation.isPending}
          onCancel={() => setJoining(false)}
          onConfirm={(message) =>
            mutation.mutateAsync({
              action: "join",
              message: message || undefined,
            })
          }
        />
      )}
    </main>
  )
}

function RevisionLoader({
  row,
  data,
  onClose,
  onSaved,
}: {
  row: OrganizationRequest
  data: Portfolio
  onClose: () => void
  onSaved: () => Promise<void>
}) {
  const path = useLocationPath(row.location_id ?? "")
  const countryId = row.country_id ?? path.data?.country.id ?? ""
  const country = useCountry(countryId)
  const types = useCountryLocationTypes(countryId)
  const pending =
    Boolean(row.location_id && path.isPending) ||
    Boolean(countryId && (country.isPending || types.isPending))
  const error = path.error ?? country.error ?? types.error
  const location = (codes: readonly string[]) =>
    path.data?.locations.find((node) =>
      codes.includes(
        types.data?.find((type) => type.id === node.location_type_id)?.code ??
          ""
      )
    )?.id ?? ""
  const initial: SetupOrganization = {
    ...initialSetup(data).organization,
    mode: "request",
    ...organizationDetailsDraft(row),
    organizationName: row.organization_name,
    organizationType: row.organization_type_id,
    organizationLogoFileId: row.logo_file_id ?? "",
    organizationEmail: row.email ?? "",
    organizationPhone: row.phone ?? "",
    organizationPhoneCountry: countryForPhone(row.phone ?? ""),
    requestLocation: {
      country: countryId,
      countryCode: (country.data ?? path.data?.country)?.is_bhutan ? "BT" : "",
      dzongkhag: location(["DZONGKHAG"]),
      gewog: location(BHUTAN_JURISDICTION_TYPES),
      chiwog: location(BHUTAN_SUBDIVISION_TYPES),
    },
  }
  return (
    <QueryState
      loading={pending}
      error={error}
      retry={() => {
        void path.refetch()
        void country.refetch()
        void types.refetch()
      }}
    >
      {!pending && !error && (
        <RevisionEditor
          row={row}
          data={data}
          initial={initial}
          onClose={onClose}
          onSaved={onSaved}
        />
      )}
    </QueryState>
  )
}

function RevisionEditor({
  row,
  data,
  initial,
  onClose,
  onSaved,
}: {
  row: OrganizationRequest
  data: Portfolio
  initial: SetupOrganization
  onClose: () => void
  onSaved: () => Promise<void>
}) {
  const [form, setForm] = useState(initial)
  const [file, setFile] = useState<File | null>(null)
  const [savedFile, setSavedFile] = useState(
    row.registration_certificate_file_id ?? null
  )
  const [logoBusy, setLogoBusy] = useState(false)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [leave, setLeave] = useState(false)
  const dirty =
    JSON.stringify(form) !== JSON.stringify(initial) ||
    Boolean(file) ||
    savedFile !== (row.registration_certificate_file_id ?? null)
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
    mutationFn: async () => {
      setRegistrationOwner(data.account.id)
      const fileId =
        file && form.registrationStatus === "REGISTERED"
          ? await uploadDocument(
              file,
              "ORGANIZATION_REGISTRATION_CERTIFICATE",
              data.account.id
            )
          : savedFile
      const input = organizationPayload(
        organizationRequestDraft(form),
        fileId ?? undefined
      )
      await editOrganizationRequest(row.id, input)
      try {
        return await organizationRequestAction(row.id, "resubmit")
      } catch (error) {
        const latest = await myOrganizationRequest(row.id)
        if (
          latest.status === "PENDING" &&
          Object.entries(input).every(
            ([key, value]) => latest[key as keyof OrganizationRequest] === value
          )
        )
          return latest
        throw error
      }
    },
    onError: (error) => {
      const next = apiFieldErrors(error, organizationDraftErrorAliases)
      setErrors(next)
      focusFormError(next)
    },
    onSuccess: async () => {
      toast.success("Updated request sent for review.")
      await onSaved()
    },
  })
  const busy = mutation.isPending || logoBusy
  function close() {
    if (!busy) {
      if (dirty) setLeave(true)
      else onClose()
    }
  }
  return (
    <>
      <CatalogEditorSection
        title="Update organization / institution request"
        description="Address the review feedback, then send the same request for another review."
        icon={Building2}
        onClose={close}
        pending={busy}
      >
        {row.review_comment && (
          <p className="mb-6 border-l-2 border-primary/40 pl-4 text-sm whitespace-pre-wrap">
            {row.review_comment}
          </p>
        )}
        <form
          noValidate
          className="space-y-5"
          onSubmit={(event) => {
            event.preventDefault()
            const next = validateOrganization(
              organizationRequestDraft(form),
              true
            )
            Object.assign(
              next,
              organizationCertificateErrors(
                form.registrationStatus,
                file,
                savedFile
              )
            )
            setErrors(next)
            focusFormError(next)
            if (!Object.keys(next).length && !busy) mutation.mutate()
          }}
        >
          <SetupOrganizationFields
            value={form}
            onChange={(update) => {
              setForm(update)
              setErrors((previous) =>
                clearChangedOrganizationErrors(
                  previous,
                  organizationRequestDraft(form),
                  organizationRequestDraft(update(form))
                )
              )
            }}
            errors={errors}
            disabled={busy}
            data={data}
            file={file}
            fileName={
              savedFile
                ? "Previously submitted registration certificate"
                : undefined
            }
            onFileChange={(file) => {
              setFile(file)
              setErrors((current) => {
                const next = { ...current }
                delete next.registrationCertificate
                return next
              })
            }}
            onFileRemove={() => {
              setFile(null)
              setSavedFile(null)
            }}
            onLogoBusyChange={setLogoBusy}
            requestOnly
          />
          {mutation.isError && (
            <p role="alert" className="text-sm text-destructive">
              {managementError(mutation.error)}
            </p>
          )}
          <div className="flex flex-wrap justify-end gap-3 border-t pt-5">
            <Button
              variant="ghost"
              type="button"
              onClick={close}
              disabled={busy}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={busy}>
              {busy ? "Sending…" : "Save and resubmit"}
            </Button>
          </div>
        </form>
      </CatalogEditorSection>
      <AlertDialog open={leave} onOpenChange={setLeave}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Leave without saving?</AlertDialogTitle>
            <AlertDialogDescription>
              Your unsaved request changes will be lost.
            </AlertDialogDescription>
            <div className="flex flex-wrap justify-end gap-3">
              <Button variant="outline" onClick={() => setLeave(false)}>
                Keep editing
              </Button>
              <Button variant="destructive" onClick={onClose}>
                Leave without saving
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </>
  )
}
