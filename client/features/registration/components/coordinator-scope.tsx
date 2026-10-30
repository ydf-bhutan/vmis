"use client"
import { Button } from "@/components/ui/button"
import { DocumentUpload } from "@/features/registration/components/document-upload"
import { OrganizationPicker } from "@/features/registration/components/organization-picker"
import type { RegistrationFieldProps } from "@/features/registration/components/registration-field"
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
  field,
  districts,
  countries,
  onLocationChange,
  organizationTypes,
  disabled = false,
}: {
  kind: "cluster" | "dzongkhag"
  draft: OrganizationDraft
  errors: Partial<Record<keyof OrganizationDraft, string>>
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
}) {
  return (
    <div className="flex flex-col gap-5">
      <RegistrationLocationFields
        draft={draft}
        countries={countries}
        districts={districts}
        onChange={onLocationChange}
        errors={errors}
        disabled={disabled}
      />
      {kind === "dzongkhag" ? (
        <p className="rounded-lg bg-muted/35 px-4 py-3 text-xs leading-6 text-muted-foreground">
          Dzongkhag coordination is available in Bhutan. Your application will
          be reviewed before any coordinator role or district assignment is
          granted.
        </p>
      ) : requestOrganization ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-accent/40 p-4">
            <div>
              <h3 className="text-sm font-medium">
                Request to add an organization
              </h3>
              <p className="mt-1 text-xs text-muted-foreground">
                The organization and coordinator application are reviewed
                separately.
              </p>
            </div>
            <Button
              type="button"
              variant="outline"
              disabled={disabled}
              onClick={() => onRequestChange(false)}
            >
              Use a listed organization
            </Button>
          </div>
          {field("organizationName", "Organization / institution name", {
            required: true,
            maxLength: 255,
            autoComplete: "organization",
          })}
          {field("organizationType", "Organization type", {
            required: true,
            options: organizationTypes.map((row) => ({
              label: row.name,
              value: row.id,
            })),
          })}
          {field("organizationAddress", "Organization address", {
            required: true,
            type: "textarea",
            maxLength: 2000,
          })}
          {field("organizationEmail", "Organization contact email", {
            type: "email",
            autoComplete: "email",
          })}
          {field("organizationPhone", "Organization contact number", {
            type: "tel",
            maxLength: 30,
          })}
          {field("referenceNumber", "Registration / reference number", {
            maxLength: 100,
          })}
          <DocumentUpload
            id="organizationSupporting"
            label="Organization supporting document"
            file={supportingFile}
            onChange={onSupportingChange}
            disabled={disabled}
          />
        </>
      ) : (
        <OrganizationPicker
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
