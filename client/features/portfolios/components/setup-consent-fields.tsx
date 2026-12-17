"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import type { Dispatch, SetStateAction } from "react"
import Link from "next/link"
import { ArrowUpRight, FileText } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Separator } from "@/components/ui/separator"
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
    <div className="space-y-6">
      <div className="space-y-1.5">
        <h2 className="font-semibold">Parent / guardian consent</h2>
        <p className="text-sm text-muted-foreground">
          {!volunteer
            ? "Guardian consent applies to volunteer participation. It is not required to complete a coordinator applicant's profile."
            : required
              ? "Upload the signed consent form and add your guardian's details. Both are sent for review when you finish your profile."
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
          className="min-w-0 space-y-6 disabled:opacity-60"
        >
          {!canUpload && (
            <p role="alert" className="text-sm text-destructive">
              Your account does not have permission to upload consent. Contact
              an administrator.
            </p>
          )}
          <div className="flex flex-col gap-3 rounded-lg bg-muted/50 p-4 sm:flex-row sm:items-center">
            <FileText
              aria-hidden="true"
              className="hidden size-5 shrink-0 text-muted-foreground sm:block"
            />
            <div className="min-w-0 flex-1 space-y-0.5">
              <p className="text-sm font-medium">Consent form template</p>
              <p className="text-sm text-muted-foreground">
                Download it from Resources, then have your parent or guardian
                sign it.
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              nativeButton={false}
              className="self-start sm:self-center"
              render={
                <Link
                  href="/resources?q=consent#resource-library"
                  target="_blank"
                  rel="noopener noreferrer"
                />
              }
            >
              Get template
              <ArrowUpRight aria-hidden="true" />
            </Button>
          </div>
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
            helpText="Saved privately with your draft until you finish your profile."
          />
          {current?.status === "REVISION_REQUIRED" && (
            <p className="text-sm text-muted-foreground">
              Keep the submitted document unless the reviewer asked for a
              replacement.
            </p>
          )}
          <Separator />
          <div className="space-y-1.5">
            <h3 className="text-sm font-semibold">Guardian details</h3>
            <p className="text-sm text-muted-foreground">
              Used only to confirm consent and keep volunteers safe. See the{" "}
              <Link
                href="/privacy#children"
                target="_blank"
                rel="noopener noreferrer"
                className="font-medium text-foreground underline underline-offset-4"
              >
                privacy policy
              </Link>
              .
            </p>
          </div>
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
