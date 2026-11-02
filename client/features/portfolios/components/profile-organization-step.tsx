"use client"

import { apiFieldErrors, focusFormError } from "@/lib/api/form-errors"
import { organizationCertificateErrors } from "@/features/organizations/schemas/organization-details-schema"
import {
  organizationDraftErrorAliases,
  clearChangedOrganizationErrors,
} from "@/features/organizations/types/details"

import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react"
import { useMutation } from "@tanstack/react-query"
import { Building2 } from "lucide-react"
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
import { validateReviewReason } from "@/features/management/components/review-reason"
import { useRefreshAccount } from "@/features/account/hooks/use-account"
import {
  validateOrganization,
  validId,
} from "@/features/registration/lib/validation"
import { organizationPayload } from "@/features/registration/lib/payloads"
import { submitOrganization } from "@/features/registration/lib/submission"
import {
  setRegistrationOwner,
  uploadDocument,
} from "@/features/registration/api/registration-api"
import { getMyPortfolio, saveProfileOrganization } from "../api"
import { initialSetup, organizationRequestDraft } from "../lib/setup-draft"
import { SetupOrganizationFields } from "./setup-organization-fields"
import type { Portfolio } from "../types"

export function ProfileOrganizationStep({
  data,
  onSaved,
  onClose,
  onBack,
  progress,
  requestOnly = false,
}: {
  data: Portfolio
  onSaved: (data: Portfolio, organizationRequest?: boolean) => void
  onClose: () => void
  onBack?: () => void
  progress?: ReactNode
  requestOnly?: boolean
}) {
  const [original] = useState(() => {
    const initial = initialSetup(data).organization
    if (!requestOnly) return initial
    return {
      ...initial,
      mode: "request" as const,
      organizationId: "",
      organizationName: "",
      organizationType: "",
      organizationLogoFileId: "",
      organizationEmail: "",
      organizationPhone: "",
      referenceNumber: "",
      requestLocation: undefined,
    }
  })
  const [draft, setDraft] = useState(original)
  const [logoBusy, setLogoBusy] = useState(false)
  const [document, setDocument] = useState<File | null>(null)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [discard, setDiscard] = useState<"close" | "back" | null>(null)
  const submittedRequest = useRef<{ key: string } | null>(null)
  const refresh = useRefreshAccount()
  const dirty =
    JSON.stringify(draft) !== JSON.stringify(original) || Boolean(document)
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
      if (draft.mode === "independent") {
        if (data.organization_setup?.required !== false)
          throw new Error("Select an organization / institution to continue.")
        return getMyPortfolio()
      }
      if (draft.mode === "pending") return getMyPortfolio()
      if (draft.mode === "request") {
        setRegistrationOwner(data.account.id)
        const fileId =
          document && draft.registrationStatus === "REGISTERED"
            ? await uploadDocument(
                document,
                "ORGANIZATION_REGISTRATION_CERTIFICATE",
                data.account.id
              )
            : undefined
        const payload = organizationPayload(
          organizationRequestDraft(draft),
          fileId
        )
        const key = JSON.stringify(payload)
        if (submittedRequest.current?.key !== key) {
          await submitOrganization(payload)
          submittedRequest.current = { key }
        }
        return getMyPortfolio()
      }
      return saveProfileOrganization(
        draft.organizationId,
        draft.applicationMessageHtml
      )
    },
    onError: (error) => {
      const next = apiFieldErrors(error, organizationDraftErrorAliases)
      setErrors(next)
      focusFormError(next)
    },
    onSuccess: async (saved) => {
      if (draft.mode === "request" || draft.mode === "existing")
        toast.success(
          draft.mode === "request"
            ? "Organization / Institution request sent for review."
            : "Organization / Institution affiliation saved."
        )
      await refresh()
      onSaved(saved, draft.mode === "request" || draft.mode === "pending")
    },
  })
  function leave(target: "back" | "close") {
    if (mutation.isPending || logoBusy) return
    if (dirty) setDiscard(target)
    else (target === "back" ? onBack : onClose)?.()
  }
  function submit(event: FormEvent) {
    event.preventDefault()
    if (mutation.isPending || logoBusy) return
    const next =
      draft.mode === "request"
        ? validateOrganization(organizationRequestDraft(draft), true)
        : draft.mode === "existing"
          ? {
              ...(!validId(draft.organizationId)
                ? {
                    organizationId:
                      "Select an organization / institution or request to add it.",
                  }
                : {}),
              ...(validateReviewReason(draft.applicationMessageHtml, false)
                .error
                ? {
                    applicationMessageHtml: validateReviewReason(
                      draft.applicationMessageHtml,
                      false
                    ).error,
                  }
                : {}),
            }
          : {}
    if (draft.mode === "request")
      Object.assign(
        next,
        organizationCertificateErrors(draft.registrationStatus, document)
      )
    setErrors(next)
    focusFormError(next)
    if (!Object.keys(next).length) mutation.mutate()
  }
  return (
    <>
      <RecordPage
        title={
          requestOnly
            ? "Request to add an organization / institution"
            : progress
              ? "Complete your profile"
              : "Join an organization / institution"
        }
        description={
          requestOnly
            ? "Provide the organization / institution details for review. It will be added to VMIS after approval."
            : "Choose a listed organization / institution or request to add your institution."
        }
        icon={Building2}
        onClose={() => leave("close")}
        pending={mutation.isPending || logoBusy}
      >
        {progress}
        <form className="space-y-5" onSubmit={submit} noValidate>
          <SetupOrganizationFields
            value={draft}
            onChange={(update) => {
              setDraft(update)
              setErrors((previous) =>
                clearChangedOrganizationErrors(
                  previous,
                  organizationRequestDraft(draft),
                  organizationRequestDraft(update(draft))
                )
              )
            }}
            errors={errors}
            disabled={mutation.isPending || logoBusy}
            data={data}
            requestOnly={requestOnly}
            onLogoBusyChange={setLogoBusy}
            file={document}
            onFileChange={(file) => {
              setDocument(file)
              setErrors((current) => {
                const next = { ...current }
                delete next.registrationCertificate
                return next
              })
            }}
            onFileRemove={() => setDocument(null)}
          />
          {mutation.isError && (
            <p role="alert" className="text-sm text-destructive">
              {managementError(mutation.error)}
            </p>
          )}
          <div className="flex flex-wrap justify-end gap-3 border-t pt-5">
            <Button
              type="button"
              variant="outline"
              disabled={mutation.isPending || logoBusy}
              onClick={() => leave("close")}
            >
              Cancel
            </Button>
            {onBack && (
              <Button
                type="button"
                variant="outline"
                disabled={mutation.isPending || logoBusy}
                onClick={() => leave("back")}
              >
                Previous step
              </Button>
            )}
            <Button type="submit" disabled={mutation.isPending || logoBusy}>
              {mutation.isPending || logoBusy
                ? "Saving…"
                : progress
                  ? "Save and continue"
                  : draft.mode === "request"
                    ? "Send organization / institution request"
                    : draft.mode === "pending"
                      ? "View request status"
                      : draft.mode === "independent"
                        ? "Done"
                        : "Join organization / institution"}
            </Button>
          </div>
        </form>
      </RecordPage>
      <AlertDialog
        open={Boolean(discard)}
        onOpenChange={(open) => {
          if (!open) setDiscard(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              Discard Organization / Institution changes?
            </AlertDialogTitle>
            <AlertDialogDescription>
              Your unsaved organization details will be lost.
            </AlertDialogDescription>
            <div className="flex justify-end gap-3">
              <Button variant="outline" onClick={() => setDiscard(null)}>
                Keep editing
              </Button>
              <Button
                variant="destructive"
                onClick={() => (discard === "back" ? onBack : onClose)?.()}
              >
                Discard changes
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </>
  )
}
