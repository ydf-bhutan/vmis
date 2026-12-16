"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import type { Dispatch, SetStateAction } from "react"
import Link from "next/link"
import { DocumentUpload } from "@/features/registration/components/document-upload"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { DocumentAction } from "@/features/management/components/workflow-ui"
import { ReviewContent } from "@/features/management/components/review-reason"
import { workflowLabel } from "@/features/management/lib/workflow"
import type { SetupConsent } from "../lib/setup-draft"
import type { OwnerConsent } from "../api"

export function SetupConsentFields({
  value,
  onChange,
  current,
  required,
  volunteer,
  disabled,
  canUpload,
  file,
  fileName,
  onFileChange,
  onRemoveSaved,
  errors,
}: {
  value: SetupConsent
  onChange: Dispatch<SetStateAction<SetupConsent>>
  current: OwnerConsent | null
  required: boolean
  volunteer: boolean
  disabled: boolean
  canUpload: boolean
  file: File | null
  fileName: string
  onFileChange: (file: File | null) => void
  onRemoveSaved: () => void
  errors: Record<string, string>
}) {
  const readonly =
    current?.status === "PENDING" || current?.status === "VERIFIED"
  return (
    <div className="space-y-5">
      <div className="space-y-2">
        <h2 className="font-semibold">Parent / guardian consent</h2>
        <p className="text-sm text-muted-foreground">
          {!volunteer
            ? "Guardian consent applies to volunteer participation. It is not required to complete a coordinator applicant's profile."
            : required
              ? "Add the guardian details and signed PDF. They will be sent for review when you finish your profile."
              : "Guardian consent is not required under the current policy for your date of birth."}
        </p>
      </div>
      {current && (
        <div className="space-y-3">
          <StatusBadge>{workflowLabel(current.status)}</StatusBadge>
          {current.review_comment && (
            <ReviewContent
              html={current.review_comment_html}
              text={current.review_comment}
            />
          )}
          <DocumentAction
            path="/api/v1/me/volunteer-consent/document-url"
            label="View submitted consent"
          />
          {readonly && (
            <p className="text-sm text-muted-foreground">
              Your existing consent will be retained. You do not need to submit
              it again.
            </p>
          )}
        </div>
      )}
      {volunteer && required && !readonly && (
        <fieldset
          disabled={disabled || !canUpload}
          className="min-w-0 space-y-5 disabled:opacity-60"
        >
          {!canUpload && (
            <p role="alert" className="text-sm text-destructive">
              Your account does not have permission to upload consent. Contact
              an administrator.
            </p>
          )}
          <DocumentUpload
            id="profile-consent"
            label="Consent form"
            required={current?.status !== "REVISION_REQUIRED"}
            file={file}
            savedFileName={fileName || undefined}
            onChange={onFileChange}
            onRemoveSaved={onRemoveSaved}
            disabled={disabled || !canUpload}
            error={errors.document}
            helpText="One signed PDF, up to 10 MB. Save progress keeps it privately with your draft; Finish profile sends it for review."
          />
          {current?.status === "REVISION_REQUIRED" && (
            <p className="text-sm text-muted-foreground">
              Keep the submitted document unless the reviewer asked for a
              replacement.
            </p>
          )}
          <p className="text-sm text-muted-foreground">
            We use guardian details only to confirm consent and keep volunteers
            safe. Read the{" "}
            <Link
              href="/privacy#children"
              target="_blank"
              className="font-medium text-foreground underline underline-offset-4"
            >
              privacy policy
            </Link>{" "}
            with your parent or guardian.
          </p>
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
                value={value[name]}
                onChange={(key, next) =>
                  onChange((previous) => ({ ...previous, [key]: next }))
                }
                type={
                  name === "guardianPhone"
                    ? "tel"
                    : name === "guardianEmail"
                      ? "email"
                      : "text"
                }
                required={name !== "guardianEmail"}
                maxLength={
                  name === "guardianName"
                    ? 150
                    : name === "guardianRelationship"
                      ? 100
                      : name === "guardianEmail"
                        ? 255
                        : 30
                }
                phoneCountry={value.guardianPhoneCountry}
                onPhoneCountryChange={(guardianPhoneCountry) =>
                  onChange((previous) => ({
                    ...previous,
                    guardianPhoneCountry,
                  }))
                }
                error={errors[name]}
                disabled={disabled || !canUpload}
              />
            ))}
          </div>
        </fieldset>
      )}
    </div>
  )
}
