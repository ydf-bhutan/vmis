"use client"
import { StatusBadge } from "@/components/ui/status-badge"
import { ReviewContent } from "@/features/management/components/review-reason"

import Link from "next/link"
import { useEffect, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ShieldCheck } from "lucide-react"
import { toast } from "sonner"
import type { CountryCode } from "libphonenumber-js/max"
import { Button } from "@/components/ui/button"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Card, CardContent } from "@/components/ui/card"
import { organizationDate } from "@/features/organization-memberships/api/owner-api"
import {
  AlertDialog,
  AlertDialogPortal,
  AlertDialogBackdrop,
  AlertDialogPopup,
  AlertDialogTitle,
  AlertDialogDescription,
} from "@/components/ui/alert-dialog"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { QueryState } from "@/features/locations/components/management-controls"
import { ConsentDocumentPreview } from "@/features/volunteer-consents/components/consent-document-preview"
import {
  managementError,
  workflowLabel,
} from "@/features/management/lib/workflow"
import { OwnerReviewHistory } from "@/features/organization-memberships/components/owner-review-history"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { ConsentUpload } from "@/features/registration/components/consent-upload"
import {
  uploadDocument,
  setRegistrationOwner,
  registrationRequest,
} from "@/features/registration/api/registration-api"
import {
  countryForPhone,
  phoneForApi,
  registrationPhoneError,
} from "@/features/registration/lib/phone"
import { validEmail } from "@/features/registration/lib/validation"
import { getOwnConsent as getConsent, type OwnerConsent } from "../api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { profileHref, type ProfileApplication } from "../lib/profile-paths"
import type { Portfolio } from "../types"

export function ProfileConsentManager({
  data,
  onClose,
  application,
}: {
  data: Portfolio
  onClose: () => void
  application?: ProfileApplication
}) {
  const query = useQuery({
    queryKey: ["owner-consent", data.account.id],
    queryFn: ({ signal }) => getConsent(signal),
    retry: false,
  })
  return (
    <QueryState
      loading={query.isPending}
      error={query.error}
      retry={() => void query.refetch()}
    >
      {query.isSuccess && (
        <ConsentEditor
          key={`${query.data?.id ?? "new"}:${query.data?.status ?? "new"}`}
          data={data}
          current={query.data}
          onClose={onClose}
          application={application}
          onSaved={async () => {
            await query.refetch()
          }}
        />
      )}
    </QueryState>
  )
}

function ConsentEditor({
  data,
  current,
  onClose,
  onSaved,
  application,
}: {
  data: Portfolio
  current: OwnerConsent | null
  onClose: () => void
  onSaved: () => Promise<void>
  application?: ProfileApplication
}) {
  const cache = useQueryClient()
  const initial = {
    guardianName: current?.guardian_name ?? "",
    guardianRelationship: current?.guardian_relationship ?? "",
    guardianPhone: current?.guardian_phone ?? "",
    guardianEmail: current?.guardian_email ?? "",
  }
  const [form, setForm] = useState(initial)
  const [phoneCountry, setPhoneCountry] = useState<CountryCode>(
    countryForPhone(initial.guardianPhone)
  )
  const [file, setFile] = useState<File | null>(null)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [leave, setLeave] = useState(false)
  const canEdit =
    data.account.permissions.includes("profile.update") &&
    data.account.permissions.includes("files.upload")
  const editing =
    canEdit &&
    data.eligibility.profile_complete &&
    data.eligibility.consent_required &&
    (!current || ["REJECTED", "REVISION_REQUIRED"].includes(current.status))
  const dirty =
    JSON.stringify(form) !== JSON.stringify(initial) || Boolean(file)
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
      const documentId = file
        ? await uploadDocument(file, "GUARDIAN_CONSENT", data.account.id)
        : current?.document_file_id
      const input = {
        guardian_name: form.guardianName.trim(),
        guardian_relationship: form.guardianRelationship.trim(),
        guardian_phone: phoneForApi(form.guardianPhone),
        guardian_email: form.guardianEmail.trim() || null,
        document_file_id: documentId,
      }
      try {
        await registrationRequest(
          "/me/volunteer-consent",
          current?.status === "REVISION_REQUIRED" ? "PATCH" : "POST",
          input
        )
        if (current?.status === "REVISION_REQUIRED")
          await registrationRequest("/me/volunteer-consent/resubmit", "POST")
      } catch (error) {
        const latest = await getConsent()
        if (!(
          latest?.status === "PENDING" &&
          latest.document_file_id === documentId &&
          latest.guardian_name === input.guardian_name &&
          latest.guardian_relationship === input.guardian_relationship &&
          latest.guardian_phone === input.guardian_phone &&
          (latest.guardian_email ?? null) === input.guardian_email
        ))
          throw error
      }
    },
    onSuccess: async () => {
      toast.success("Consent sent for review.")
      await Promise.all([
        onSaved(),
        cache.invalidateQueries({ queryKey: userQueryKeys.all }),
        cache.invalidateQueries({ queryKey: ["onboarding"] }),
      ])
    },
  })
  function close() {
    if (!mutation.isPending) {
      if (dirty) setLeave(true)
      else onClose()
    }
  }
  return (
    <>
      <CatalogEditorSection
        wide={Boolean(current)}
        title="Guardian consent"
        description="Submit consent, view its status, and respond to review feedback."
        icon={ShieldCheck}
        onClose={close}
        pending={mutation.isPending}
      >
        <div
          className={
            current
              ? "grid min-w-0 items-start gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(360px,1fr)]"
              : "space-y-6"
          }
        >
          {current && (
            <ConsentDocumentPreview
              key={`${current.id}:${current.document_file_id}`}
              id={current.id}
              fileId={current.document_file_id}
              updatedAt={current.updated_at}
              mode="owner"
            />
          )}
          <div className="min-w-0 space-y-6">
            {!data.eligibility.profile_complete && (
              <p className="text-sm text-muted-foreground">
                Complete your personal details first so your consent
                requirements can be determined.{" "}
                <Link
                  className="text-primary-text underline"
                  href={profileHref(
                    data.eligibility.participation_basis === "STAFF"
                      ? "personal"
                      : "complete",
                    application
                  )}
                >
                  Complete your profile
                </Link>
              </p>
            )}
            {!data.eligibility.consent_required && (
              <p className="text-sm text-muted-foreground">
                Guardian consent is not required under the current policy.
              </p>
            )}
            {current && (
              <>
                <Card className="py-0">
                  <CardContent className="space-y-5 p-5">
                    <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                      <div className="flex min-w-0 items-start gap-3">
                        <Avatar size="lg" className="shrink-0 rounded-lg">
                          <AvatarFallback className="rounded-lg">
                            <ShieldCheck aria-hidden="true" />
                          </AvatarFallback>
                        </Avatar>
                        <div className="min-w-0 space-y-1">
                          <h2 className="text-base font-semibold">
                            Consent form
                          </h2>
                          {current.submitted_at && (
                            <p className="text-sm text-muted-foreground">
                              Submitted {organizationDate(current.submitted_at)}
                            </p>
                          )}
                        </div>
                      </div>
                      <StatusBadge className="self-start">
                        {workflowLabel(current.status)}
                      </StatusBadge>
                    </div>
                    <div className="flex flex-col gap-4 border-t pt-4 sm:flex-row sm:items-center sm:justify-between">
                      <p className="text-sm text-muted-foreground">
                        {current.status === "PENDING"
                          ? "Your consent was sent and is awaiting review."
                          : current.status === "VERIFIED"
                            ? "Your guardian consent has been verified."
                            : current.status === "REVISION_REQUIRED"
                              ? "Your reviewer has asked for changes. Follow the feedback below, then resubmit your consent."
                              : current.status === "REJECTED"
                                ? "This consent was not accepted. Check the feedback before submitting a new form."
                                : "View your submitted consent and its review history here."}
                      </p>
                    </div>
                    {!editing &&
                      (current.guardian_name ||
                        current.guardian_relationship ||
                        current.guardian_phone ||
                        current.guardian_email) && (
                        <div className="space-y-4 border-t pt-4">
                          <h3 className="text-sm font-medium">
                            Parent / guardian details
                          </h3>
                          <dl className="grid gap-x-6 gap-y-4 text-sm sm:grid-cols-2">
                            {[
                              ["Parent / guardian", current.guardian_name],
                              [
                                "Relationship to you",
                                current.guardian_relationship,
                              ],
                              ["Phone", current.guardian_phone],
                              ["Email", current.guardian_email],
                            ]
                              .filter(([, value]) => Boolean(value))
                              .map(([label, value]) => (
                                <div key={label} className="min-w-0">
                                  <dt className="text-muted-foreground">
                                    {label}
                                  </dt>
                                  <dd className="mt-1 [overflow-wrap:anywhere]">
                                    {value}
                                  </dd>
                                </div>
                              ))}
                          </dl>
                        </div>
                      )}
                  </CardContent>
                </Card>
                {(current.review_comment || current.review_comment_html) && (
                  <Card className="py-0">
                    <CardContent className="space-y-3 p-5">
                      <h2 className="text-base font-semibold">
                        Review feedback
                      </h2>
                      <ReviewContent
                        html={current.review_comment_html}
                        text={current.review_comment || ""}
                      />
                    </CardContent>
                  </Card>
                )}
              </>
            )}
            {editing && (
              <form
                className="space-y-5"
                onSubmit={(event) => {
                  event.preventDefault()
                  const next: Record<string, string> = {}
                  if (!form.guardianName.trim())
                    next.guardianName = "Enter the guardian's name."
                  if (!form.guardianRelationship.trim())
                    next.guardianRelationship = "Enter your relationship."
                  const phoneError = registrationPhoneError(
                    form.guardianPhone,
                    phoneCountry
                  )
                  if (phoneError) next.guardianPhone = phoneError
                  if (form.guardianEmail && !validEmail(form.guardianEmail))
                    next.guardianEmail = "Enter a valid email address."
                  if (!file && current?.status !== "REVISION_REQUIRED")
                    next.consent = "Select a consent form."
                  setErrors(next)
                  if (!Object.keys(next).length && !mutation.isPending)
                    mutation.mutate()
                }}
              >
                <div className="space-y-1">
                  <h2 className="text-base font-semibold">
                    {current?.status === "REVISION_REQUIRED"
                      ? "Update your consent"
                      : "Submit guardian consent"}
                  </h2>
                  <p className="text-sm text-muted-foreground">
                    Fields marked * are required.
                  </p>
                </div>
                <ConsentUpload
                  file={file}
                  onChange={setFile}
                  required={current?.status !== "REVISION_REQUIRED"}
                  error={errors.consent}
                  disabled={mutation.isPending}
                />
                {current?.status === "REVISION_REQUIRED" && (
                  <p className="text-xs text-muted-foreground">
                    Choose a replacement PDF if requested, or keep the document
                    already submitted.
                  </p>
                )}
                <div className="grid gap-4 sm:grid-cols-2">
                  {(
                    [
                      ["guardianName", "Parent or guardian name"],
                      ["guardianRelationship", "Relationship to you"],
                      ["guardianPhone", "Guardian phone number"],
                      ["guardianEmail", "Guardian email (optional)"],
                    ] as const
                  ).map(([name, label]) => (
                    <RegistrationField
                      key={name}
                      name={name}
                      label={label}
                      value={form[name]}
                      onChange={(key, value) => {
                        setForm((previous) => ({ ...previous, [key]: value }))
                        setErrors((previous) => ({ ...previous, [key]: "" }))
                      }}
                      type={
                        name === "guardianPhone"
                          ? "tel"
                          : name === "guardianEmail"
                            ? "email"
                            : "text"
                      }
                      required={name !== "guardianEmail"}
                      maxLength={
                        name === "guardianRelationship"
                          ? 100
                          : name === "guardianName"
                            ? 150
                            : name === "guardianEmail"
                              ? 255
                              : 30
                      }
                      phoneCountry={phoneCountry}
                      onPhoneCountryChange={setPhoneCountry}
                      error={errors[name]}
                      disabled={mutation.isPending}
                    />
                  ))}
                </div>
                {mutation.isError && (
                  <p role="alert" className="text-sm text-destructive">
                    {managementError(mutation.error)}
                  </p>
                )}
                <div className="flex flex-wrap justify-end gap-3 border-t pt-5">
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={close}
                    disabled={mutation.isPending}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" disabled={mutation.isPending}>
                    {mutation.isPending
                      ? "Sending…"
                      : current?.status === "REVISION_REQUIRED"
                        ? "Save and resubmit"
                        : "Submit consent"}
                  </Button>
                </div>
              </form>
            )}
            {current && (
              <OwnerReviewHistory actions={current.actions ?? []} collapsible />
            )}
          </div>
        </div>
      </CatalogEditorSection>
      <AlertDialog open={leave} onOpenChange={setLeave}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Leave without saving?</AlertDialogTitle>
            <AlertDialogDescription>
              Your unsaved consent details will be lost.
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
