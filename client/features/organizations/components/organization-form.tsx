"use client"
import { useId, useState, useRef } from "react"
import { Button } from "@/components/ui/button"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { DocumentUpload } from "@/features/registration/components/document-upload"
import { uploadRegistrationCertificate } from "../api/registration-certificates-api"
import { OrganizationProfileFields } from "./organization-profile-fields"
import {
  organizationDetailsDraft,
  organizationDetailsPayload,
  organizationDetailsErrors,
  organizationAdminErrorAliases,
} from "../types/details"
import { OrganizationLogoUpload } from "./organization-logo"
import { useLocationPath } from "@/features/locations/hooks/use-public-locations"
import type { LocationSummary } from "@/features/locations/types"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  apiFieldErrors,
  zodFieldErrors,
  focusFormError,
} from "@/lib/api/form-errors"
import { organizationCertificateErrors } from "../schemas/organization-details-schema"
import { phoneForApi } from "@/features/registration/lib/phone"
import {
  organizationMetadataSchema,
  organizationSchema,
} from "../schemas/organization-schema"
import type { Organization } from "../types/organization"
import { useSaveOrganization } from "../hooks/use-organizations"
import {
  RecordPage,
  QueryState,
} from "@/features/management/components/workflow-ui"
import {
  AdminTypeChoice,
  OrganizationTypeChoice,
  LocationFilter,
} from "@/features/management/components/management-selectors"
import { managementError } from "@/features/management/lib/workflow"
export function OrganizationForm({
  organization,
  onClose,
}: {
  organization?: Organization
  onClose: () => void
}) {
  const auth = useCurrentUser()
  const [certificateFile, setCertificateFile] = useState<File | null>(null)
  const [certificateId, setCertificateId] = useState(
    organization?.registration_certificate_file_id ?? null
  )
  const [uploadingCertificate, setUploadingCertificate] = useState(false)
  const [details, setDetails] = useState({
    ...organizationDetailsDraft(organization ?? {}),
    referenceNumber: organization?.registration_number ?? "",
  })
  const [logoBusy, setLogoBusy] = useState(false)
  const [logoId, setLogoId] = useState(organization?.logo_file_id ?? "")
  const access = usePermissions(),
    mutation = useSaveOrganization(),
    id = useId(),
    lock = useRef(false)
  const [fields, setFields] = useState({
    name: organization?.name ?? "",
    organization_type_id: organization?.organization_type_id ?? "",
    email: organization?.email ?? "",
    phone: organization?.phone ?? "",

    latitude: String(organization?.latitude ?? ""),
    longitude: String(organization?.longitude ?? ""),
  })
  const [location, setLocation] = useState<LocationSummary | null | undefined>(
    undefined
  )
  const path = useLocationPath(organization?.location_id ?? "")
  const [country, setCountry] = useState<string | undefined>(undefined)
  const selectedLocation =
    location === undefined ? (path.data?.locations.at(-1) ?? null) : location
  const [errors, setErrors] = useState<Record<string, string>>({}),
    [error, setError] = useState("")
  function values() {
    return {
      ...fields,
      country_id:
        country ?? organization?.country_id ?? path.data?.country.id ?? null,
      ...organizationDetailsPayload(details, certificateId),
      email: fields.email.trim() || null,
      phone: fields.phone.trim() ? phoneForApi(fields.phone) : null,
      logo_file_id: logoId || null,
      location_id:
        location === undefined
          ? (organization?.location_id ?? null)
          : (location?.id ?? null),
      latitude: fields.latitude.trim() ? Number(fields.latitude) : null,
      longitude: fields.longitude.trim() ? Number(fields.longitude) : null,
    }
  }
  function metadataErrors() {
    const result = organizationMetadataSchema.safeParse(values())
    if (result.success) return {}
    return Object.fromEntries(
      Object.entries(zodFieldErrors(result.error)).map(([key, message]) => [
        organizationAdminErrorAliases[key] ?? key,
        message,
      ])
    )
  }
  function showErrors(next: Record<string, string>) {
    setErrors(next)
    focusFormError(next)
  }
  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (mutation.isPending || logoBusy || uploadingCertificate || lock.current)
      return
    const detailErrors = {
      ...metadataErrors(),
      ...organizationDetailsErrors(details),
      ...organizationCertificateErrors(
        details.registrationStatus,
        certificateFile,
        certificateId
      ),
    }
    if (Object.keys(detailErrors).length) {
      showErrors(detailErrors)
      return
    }
    const input = organizationMetadataSchema.safeParse(values())
    if (!input.success) return
    lock.current = true
    setErrors({})
    setError("")
    try {
      let uploadedId = certificateId
      if (details.registrationStatus === "REGISTERED" && certificateFile) {
        if (!auth.data?.id)
          throw new Error("Your account could not be loaded. Try again.")
        setUploadingCertificate(true)
        uploadedId = await uploadRegistrationCertificate(
          certificateFile,
          auth.data.id
        )
        setCertificateId(uploadedId)
        setCertificateFile(null)
      }
      await mutation.mutateAsync({
        id: organization?.id,
        input: organizationSchema.parse({
          ...input.data,
          registration_certificate_file_id:
            details.registrationStatus === "REGISTERED" ? uploadedId : null,
        }),
      })
      onClose()
    } catch (cause) {
      const serverErrors = apiFieldErrors(cause, organizationAdminErrorAliases)
      if (Object.keys(serverErrors).length) {
        showErrors(serverErrors)
        setError("Please correct the highlighted fields.")
      } else setError(managementError(cause))
    } finally {
      setUploadingCertificate(false)
      lock.current = false
    }
  }
  function textField(
    key: keyof typeof fields,
    label: string,
    type = "text",
    max = 255
  ) {
    return (
      <RegistrationField
        name={key}
        label={label}
        value={fields[key]}
        required={key === "name"}
        optional={key !== "name"}
        maxLength={max}
        type={type === "number" ? "text" : (type as "text" | "email" | "tel")}
        inputMode={type === "number" ? "decimal" : undefined}
        error={errors[key]}
        validate={() => metadataErrors()[key]}
        onChange={(name, value) => {
          setFields((current) => ({ ...current, [name]: value }))
          setErrors((previous) => {
            const next = { ...previous }
            delete next[name]
            return next
          })
        }}
      />
    )
  }

  return (
    <RecordPage
      title={
        organization
          ? "Edit Organization / Institution"
          : "Add Organization / Institution"
      }
      description="Manage organization / institution information and location."
      onClose={onClose}
      pending={mutation.isPending || logoBusy || uploadingCertificate}
    >
      <form
        onSubmit={(event) => void submit(event)}
        className="space-y-5"
        noValidate
      >
        <p className="text-sm text-muted-foreground">
          Fields marked * are required. Other fields are optional.
        </p>
        <fieldset
          disabled={mutation.isPending || logoBusy || uploadingCertificate}
          className="min-w-0 space-y-4"
        >
          {textField("name", "Organization / Institution name")}
          {access.can("organizations.types.manage") ? (
            <AdminTypeChoice
              required
              error={errors.organization_type_id}
              validate={() => metadataErrors().organization_type_id}
              value={fields.organization_type_id}
              onChange={(organization_type_id) => {
                setFields({ ...fields, organization_type_id })
                setErrors((current) => {
                  const next = { ...current }
                  delete next.organization_type_id
                  return next
                })
              }}
            />
          ) : (
            <OrganizationTypeChoice
              required
              error={errors.organization_type_id}
              validate={() => metadataErrors().organization_type_id}
              value={fields.organization_type_id}
              onChange={(organization_type_id) => {
                setFields({ ...fields, organization_type_id })
                setErrors((current) => {
                  const next = { ...current }
                  delete next.organization_type_id
                  return next
                })
              }}
            />
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            {textField("email", "Email", "email")}
            {textField("phone", "Phone", "tel", 30)}
          </div>
          <OrganizationProfileFields
            registrationStatus={details.registrationStatus}
            field={(name, label, props) => (
              <RegistrationField
                {...props}
                optional={!props?.required}
                validate={(value) =>
                  organizationDetailsErrors({ ...details, [name]: value })[name]
                }
                name={name}
                label={label}
                value={details[name]}
                error={errors[name]}
                onChange={(key, value) => {
                  setDetails((current) => ({ ...current, [key]: value }))
                  setErrors((previous) => {
                    const next = { ...previous }
                    delete next[key]
                    if (key === "registrationStatus") {
                      delete next.registrationCertificate
                      delete next.referenceNumber
                      delete next.registrationExemptionReason
                    }
                    return next
                  })
                }}
              />
            )}
          />
          {details.registrationStatus === "REGISTERED" && (
            <DocumentUpload
              id={`${id}-registration-certificate`}
              label="Registration certificate"
              required
              file={certificateFile}
              savedFileName={
                certificateId ? "Saved registration certificate" : undefined
              }
              onChange={(file) => {
                setCertificateFile(file)
                setErrors((current) => {
                  const next = { ...current }
                  delete next.registrationCertificate
                  return next
                })
              }}
              onRemoveSaved={() => {
                setCertificateFile(null)
                setCertificateId(null)
              }}
              error={errors.registrationCertificate}
              helpText="Upload a PDF up to 10 MB. Only authorized staff can view this certificate."
              disabled={mutation.isPending || logoBusy || uploadingCertificate}
            />
          )}
          <QueryState error={path.error} retry={() => void path.refetch()} />
          <h3 className="font-medium">
            Organization / Institution address (optional)
          </h3>
          <LocationFilter
            value={selectedLocation}
            onChange={setLocation}
            countryId={
              country ?? organization?.country_id ?? path.data?.country.id ?? ""
            }
            onCountryChange={setCountry}
            structuredOnly={false}
          />
          <OrganizationLogoUpload
            value={logoId}
            onChange={setLogoId}
            onBusyChange={setLogoBusy}
            disabled={mutation.isPending || logoBusy || uploadingCertificate}
            path={
              organization && logoId === organization.logo_file_id
                ? `/api/v1/organizations/${organization.id}/logo-url`
                : undefined
            }
          />
          <div className="grid gap-4 sm:grid-cols-2">
            {textField("latitude", "Latitude", "number")}
            {textField("longitude", "Longitude", "number")}
          </div>
        </fieldset>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={mutation.isPending || logoBusy || uploadingCertificate}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            disabled={mutation.isPending || logoBusy || uploadingCertificate}
          >
            {mutation.isPending || logoBusy || uploadingCertificate
              ? "Saving…"
              : "Save Organization / Institution"}
          </Button>
        </div>
      </form>
    </RecordPage>
  )
}
