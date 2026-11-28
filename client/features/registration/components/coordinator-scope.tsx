"use client"

import { validateOrganizationDetails } from "../lib/validation"
import { OrganizationProfileFields } from "@/features/organizations/components/organization-profile-fields"
import { OrganizationLogoUpload } from "@/features/organizations/components/organization-logo"
import { Button } from "@/components/ui/button"
import { DocumentUpload } from "@/features/registration/components/document-upload"
import { OrganizationPicker } from "@/features/registration/components/organization-picker"
import type { RegistrationFieldProps } from "@/features/registration/components/registration-field"
import { RegistrationField } from "@/features/registration/components/registration-field"
import type { OrganizationDraft } from "@/features/registration/types/registration"
import type {
  DirectoryItem,
  Organization,
} from "@/features/registration/types/api"
import type { ReactNode } from "react"
import { RegistrationLocationFields } from "./registration-location-fields"
import type { RegistrationCountry } from "../types/api"

type FieldRenderer = (
  name: keyof OrganizationDraft,
  label: string,
  props?: Omit<
    RegistrationFieldProps<keyof OrganizationDraft>,
    "name" | "label" | "value" | "error" | "onChange"
  >
) => ReactNode
export function CoordinatorScope({
  kind,
  draft,
  errors,
  requestOrganization,
  onRequestChange,
  onSelectOrganization,
  supportingFile,
  onSupportingChange,
  field: renderField,
  districts,
  countries,
  onLocationChange,
  organizationTypes,
  disabled = false,
  savedSupportingFileName,
  onRemoveSavedSupporting,
  context = "application",
  showSupportingDocument = true,
  onLogoChange,
  onLogoBusyChange,
  organizationLabel = "Organization / Institution",
  allowExistingOrganization = true,
}: {
  kind: "cluster" | "dzongkhag"
  draft: OrganizationDraft
  errors: Partial<
    Record<keyof OrganizationDraft | "registrationCertificate", string>
  >
  requestOrganization: boolean
  onRequestChange: (request: boolean) => void
  onSelectOrganization: (organization: Organization) => void
  supportingFile: File | null
  onSupportingChange: (file: File | null) => void
  field: FieldRenderer
  districts: DirectoryItem[]
  countries: RegistrationCountry[]
  onLocationChange: (
    name: "country" | "dzongkhag" | "gewog" | "chiwog",
    value: string
  ) => void
  organizationTypes: DirectoryItem[]
  disabled?: boolean
  savedSupportingFileName?: string
  onRemoveSavedSupporting?: () => void
  context?: "application" | "profile" | "registration"
  showSupportingDocument?: boolean
  onLogoChange?: (id: string) => void
  onLogoBusyChange?: (busy: boolean) => void
  organizationLabel?: string
  allowExistingOrganization?: boolean
}) {
  const field: FieldRenderer = (name, label, props = {}) =>
    renderField(name, label, {
      ...props,
      optional: !props.required,
      validate: (value) =>
        validateOrganizationDetails({ ...draft, [name]: value }, true)[name],
    })
  return (
    <div className="flex flex-col gap-5">
      {(context === "registration" ||
        (requestOrganization && kind === "cluster")) && (
        <section className="space-y-3">
          {requestOrganization && (
            <div className="space-y-1">
              <h3 className="font-medium">
                Organization / Institution address
              </h3>
              <p className="text-sm text-muted-foreground">
                Enter the Organization / Institution’s address. Check any
                prefilled details before continuing.
              </p>
            </div>
          )}
          <RegistrationLocationFields
            draft={draft}
            countries={countries}
            districts={districts}
            onChange={onLocationChange}
            errors={errors}
            disabled={disabled}
          />
        </section>
      )}
      {kind === "dzongkhag" ? (
        <RegistrationField
          name="dzongkhag"
          label="Dzongkhag to coordinate"
          value={draft.dzongkhag}
          onChange={onLocationChange}
          options={districts.map((district) => ({
            value: district.id,
            label: district.name,
          }))}
          required
          searchable
          disabled={disabled}
          error={errors.dzongkhag}
          placeholder="Select a Dzongkhag"
        />
      ) : requestOrganization ? (
        <>
          {allowExistingOrganization && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-accent/40 p-4">
              <div>
                <h3 className="text-sm font-medium">
                  Request to add an Organization / Institution
                </h3>
                <p className="mt-1 text-xs text-muted-foreground">
                  {context === "profile"
                    ? "Your organization / institution request will be reviewed before it is listed."
                    : "The organization / institution and coordinator application are reviewed separately."}
                </p>
              </div>
              <Button
                type="button"
                variant="outline"
                disabled={disabled}
                onClick={() => onRequestChange(false)}
              >
                Use a listed Organization / Institution
              </Button>
            </div>
          )}
          {field("organizationName", "Organization / Institution name", {
            required: true,
            maxLength: 255,
            autoComplete: "organization",
          })}
          {field("organizationType", "Organization / Institution type", {
            required: true,
            options: organizationTypes.map((row) => ({
              label: row.name,
              value: row.id,
            })),
          })}
          {onLogoChange && showSupportingDocument && (
            <OrganizationLogoUpload
              value={draft.organizationLogoFileId}
              onChange={onLogoChange}
              onBusyChange={onLogoBusyChange}
              disabled={disabled}
            />
          )}
          {field(
            "organizationEmail",
            "Organization / Institution contact email",
            {
              type: "email",
              autoComplete: "email",
            }
          )}
          {field(
            "organizationPhone",
            "Organization / Institution contact number",
            {
              type: "tel",
              maxLength: 30,
            }
          )}
          <OrganizationProfileFields
            field={field}
            registrationStatus={draft.registrationStatus}
          />
          {showSupportingDocument &&
            draft.registrationStatus === "REGISTERED" && (
              <DocumentUpload
                id="organizationSupporting"
                label="Registration certificate"
                required
                error={errors.registrationCertificate}
                file={supportingFile}
                savedFileName={savedSupportingFileName}
                onRemoveSaved={onRemoveSavedSupporting}
                helpText={
                  context === "profile"
                    ? "Upload the registration certificate as a PDF (up to 10 MB). It is shared only with authorized reviewers."
                    : "Upload the registration certificate as a PDF (up to 10 MB). It is saved privately with this draft."
                }
                onChange={onSupportingChange}
                disabled={disabled}
              />
            )}
        </>
      ) : (
        <OrganizationPicker
          label={organizationLabel}
          organizationTypes={organizationTypes}
          unfiltered={context !== "registration"}
          key={`${draft.country}:${draft.dzongkhag}`}
          countryId={draft.country}
          locationId={draft.dzongkhag}
          selected={draft.organizationId}
          selectedName={draft.organizationName}
          onSelect={onSelectOrganization}
          onRequest={() => onRequestChange(true)}
          error={errors.organizationId}
          disabled={disabled}
        />
      )}
    </div>
  )
}
