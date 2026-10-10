"use client"
import { useId, useState, useRef } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { useLocationPath } from "@/features/locations/hooks/use-public-locations"
import type { LocationSummary } from "@/features/locations/types"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { organizationSchema } from "../schemas/organization-schema"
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
  const access = usePermissions(),
    mutation = useSaveOrganization(),
    id = useId(),
    lock = useRef(false)
  const [fields, setFields] = useState({
    name: organization?.name ?? "",
    organization_type_id: organization?.organization_type_id ?? "",
    registration_number: organization?.registration_number ?? "",
    email: organization?.email ?? "",
    phone: organization?.phone ?? "",
    address_text: organization?.address_text ?? "",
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
  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (mutation.isPending || lock.current) return
    const input = organizationSchema.safeParse({
      ...fields,
      country_id:
        country ?? organization?.country_id ?? path.data?.country.id ?? null,
      registration_number: fields.registration_number.trim() || null,
      email: fields.email.trim() || null,
      phone: fields.phone.trim() || null,
      address_text: fields.address_text.trim() || null,
      location_id:
        location === undefined
          ? (organization?.location_id ?? null)
          : (location?.id ?? null),
      latitude: fields.latitude.trim() ? Number(fields.latitude) : null,
      longitude: fields.longitude.trim() ? Number(fields.longitude) : null,
    })
    if (!input.success) {
      setErrors(
        Object.fromEntries(
          input.error.issues.map((issue) => [
            String(issue.path[0]),
            issue.message,
          ])
        )
      )
      return
    }
    lock.current = true
    setErrors({})
    setError("")
    try {
      await mutation.mutateAsync({ id: organization?.id, input: input.data })
      onClose()
    } catch (cause) {
      setError(managementError(cause))
    } finally {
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
      <div className="space-y-2">
        <Label htmlFor={`${id}-${key}`}>
          {label}
          {key === "name" ? " *" : ""}
        </Label>
        <Input
          id={`${id}-${key}`}
          type={type}
          step={type === "number" ? "any" : undefined}
          maxLength={max}
          value={fields[key]}
          aria-invalid={Boolean(errors[key])}
          aria-describedby={errors[key] ? `${id}-${key}-error` : undefined}
          onChange={(event) =>
            setFields({ ...fields, [key]: event.target.value })
          }
        />
        {errors[key] && (
          <p id={`${id}-${key}-error`} className="text-xs text-destructive">
            {errors[key]}
          </p>
        )}
      </div>
    )
  }
  return (
    <RecordPage
      title={organization ? "Edit Organization" : "Add Organization"}
      description="Manage organization information and location."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form
        onSubmit={(event) => void submit(event)}
        className="space-y-5"
        noValidate
      >
        <fieldset disabled={mutation.isPending} className="space-y-4">
          {textField("name", "Organization name")}
          {access.can("organizations.types.manage") ? (
            <AdminTypeChoice
              value={fields.organization_type_id}
              onChange={(organization_type_id) =>
                setFields({ ...fields, organization_type_id })
              }
            />
          ) : (
            <OrganizationTypeChoice
              value={fields.organization_type_id}
              onChange={(organization_type_id) =>
                setFields({ ...fields, organization_type_id })
              }
            />
          )}
          {errors.organization_type_id && (
            <p role="alert" className="text-xs text-destructive">
              {errors.organization_type_id}
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            {textField(
              "registration_number",
              "Registration number",
              "text",
              100
            )}
            {textField("email", "Email", "email")}
            {textField("phone", "Phone", "tel", 30)}
          </div>
          <QueryState error={path.error} retry={() => void path.refetch()} />
          <LocationFilter
            value={selectedLocation}
            onChange={setLocation}
            countryId={
              country ?? organization?.country_id ?? path.data?.country.id ?? ""
            }
            onCountryChange={setCountry}
            structuredOnly={false}
          />
          <div className="space-y-2">
            <Label htmlFor={`${id}-address`}>Address</Label>
            <Textarea
              id={`${id}-address`}
              maxLength={2000}
              value={fields.address_text}
              onChange={(event) =>
                setFields({ ...fields, address_text: event.target.value })
              }
            />
          </div>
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
            disabled={mutation.isPending}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving…" : "Save Organization"}
          </Button>
        </div>
      </form>
    </RecordPage>
  )
}
