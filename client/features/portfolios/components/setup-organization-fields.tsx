"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { useQuery } from "@tanstack/react-query"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import { publicCatalog } from "@/features/registration/api/registration-api"
import { Button } from "@/components/ui/button"
import { QueryState } from "@/features/locations/components/management-controls"
import { CoordinatorScope } from "@/features/registration/components/coordinator-scope"
import {
  RegistrationField,
  type RegistrationFieldProps,
} from "@/features/registration/components/registration-field"
import type {
  DirectoryItem,
  RegistrationOptions,
} from "@/features/registration/types/api"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"
import {
  organizationRequestDraft,
  type SetupOrganization,
} from "../lib/setup-draft"
import type { Portfolio } from "../types"
import { Label } from "@/components/ui/label"
import { ReviewReasonEditor } from "@/features/management/components/review-reason"

export function SetupOrganizationFields({
  value,
  onChange,
  errors,
  disabled,
  file,
  fileName,
  onFileChange,
  onFileRemove,
  data,
  onLogoBusyChange,
  requestOnly = false,
}: {
  value: SetupOrganization
  onChange: (update: (current: SetupOrganization) => SetupOrganization) => void
  errors: Record<string, string>
  disabled: boolean
  file: File | null
  fileName?: string
  onFileChange: (file: File | null) => void
  onFileRemove: () => void
  data: Portfolio
  onLogoBusyChange?: (busy: boolean) => void
  requestOnly?: boolean
}) {
  const countries = useCountryOptions()
  const requestDraft = organizationRequestDraft(value)
  const districts = useQuery({
    queryKey: [
      "profile",
      "request-organization-districts",
      requestDraft.country,
    ],
    queryFn: ({ signal }) =>
      publicCatalog<DirectoryItem>(
        `/locations/areas?country_id=${encodeURIComponent(requestDraft.country)}&location_type_code=DZONGKHAG`,
        signal
      ),
    enabled:
      value.mode === "request" &&
      Boolean(requestDraft.country) &&
      requestDraft.countryCode === "BT",
  })
  function changeLocation(
    name: "country" | "dzongkhag" | "gewog" | "chiwog",
    next: string
  ) {
    onChange((current) => {
      const location = { ...organizationRequestDraft(current), [name]: next }
      if (name === "country") {
        location.countryCode =
          countries.data?.find((item) => item.id === next)?.is_bhutan ? "BT" : ""
        location.dzongkhag = location.gewog = location.chiwog = ""
      } else if (name === "dzongkhag") location.gewog = location.chiwog = ""
      else if (name === "gewog") location.chiwog = ""
      return {
        ...current,
        requestLocation: {
          country: location.country,
          countryCode: location.countryCode,
          dzongkhag: location.dzongkhag,
          gewog: location.gewog,
          chiwog: location.chiwog,
        },
      }
    })
  }
  const options = useQuery({
    queryKey: ["profile", "organization-options"],
    queryFn: async ({ signal }) => {
      const [types, policy] = await Promise.all([
        apiRequest<ApiResponse<DirectoryItem[]>>("/api/v1/organization-types", {
          signal,
        }),
        apiRequest<ApiResponse<RegistrationOptions>>(
          "/api/v1/onboarding/options",
          { signal }
        ),
      ])
      return { types: types.data, policy: policy.data }
    },
  })
  const change = (
    name: keyof Omit<SetupOrganization, "requestLocation">,
    next: string
  ) => onChange((current) => ({ ...current, [name]: next }))
  const existingMembership =
    !requestOnly &&
    value.mode === "existing" &&
    Boolean(
      data.membership &&
      value.organizationId === data.membership.organization_id
    )
  const field = (
    name: keyof Omit<SetupOrganization, "requestLocation">,
    label: string,
    props: Omit<
      RegistrationFieldProps<keyof Omit<SetupOrganization, "requestLocation">>,
      "name" | "label" | "value" | "onChange"
    > = {}
  ) => (
    <RegistrationField
      {...props}
      name={name}
      label={label}
      value={value[name]}
      onChange={change}
      error={errors[name]}
      disabled={disabled || props.disabled}
      validatePhoneOnBlur={false}
      phoneCountry={
        name === "organizationPhone"
          ? value.organizationPhoneCountry
          : undefined
      }
      onPhoneCountryChange={
        name === "organizationPhone"
          ? (country) => change("organizationPhoneCountry", country)
          : undefined
      }
    />
  )
  return (
    <div className="space-y-5">
      {!requestOnly && (
        <h2 className="font-semibold">Organization / Institution</h2>
      )}
      {existingMembership && data.membership ? (
        <div className="space-y-3">
          <p className="font-medium">{data.membership.organization_name}</p>
          <StatusBadge>
            {data.membership.status === "ACTIVE"
              ? "Active membership"
              : data.membership.status === "PENDING"
                ? "Membership awaiting review"
                : "Membership changes requested"}
          </StatusBadge>
          <p className="text-sm text-muted-foreground">
            Your existing affiliation is already on your profile. You can manage
            it from My Organizations / Institutions.
          </p>
        </div>
      ) : value.mode === "pending" ? (
        <div className="space-y-3">
          <p>
            {value.organizationName ||
              data.organization_setup?.pending_request_name}
          </p>
          <StatusBadge>Request pending review</StatusBadge>
          <p className="text-sm text-muted-foreground">
            Your Organization / Institution request has already been submitted.
          </p>
          <Button
            type="button"
            variant="outline"
            disabled={disabled}
            onClick={() =>
              onChange((current) => ({ ...current, mode: "existing" }))
            }
          >
            Use a listed Organization / Institution instead
          </Button>
        </div>
      ) : value.mode === "independent" ? (
        <div className="space-y-3">
          <p>
            You can complete your profile without an Organization / Institution.
            {options.data &&
              !options.data.policy.allow_independent_volunteers &&
              " The current participation policy may require an approved affiliation before you can join activities."}
          </p>
          <Button
            type="button"
            variant="outline"
            disabled={disabled}
            onClick={() =>
              onChange((current) => ({ ...current, mode: "existing" }))
            }
          >
            Choose an Organization / Institution
          </Button>
        </div>
      ) : (
        <QueryState
          loading={options.isPending}
          error={options.error}
          retry={() => {
            void options.refetch()
          }}
        >
          {!requestOnly && (
            <div className="space-y-1 text-sm text-muted-foreground">
              <p>
                Optional: select your Organization / Institution, request to add
                it, or continue without one.
              </p>
              {!value.organizationId &&
                options.data &&
                !options.data.policy.allow_independent_volunteers && (
                  <p>
                    The current participation policy may require an approved
                    affiliation before you can join activities.
                  </p>
                )}
            </div>
          )}
          {options.data && (
            <CoordinatorScope
              context="profile"
              kind="cluster"
              draft={requestDraft}
              errors={errors}
              requestOrganization={value.mode === "request"}
              onRequestChange={(request) =>
                onChange((current) => ({
                  ...current,
                  mode: request ? "request" : "existing",
                }))
              }
              onSelectOrganization={(organization) =>
                onChange((current) => ({
                  ...current,
                  organizationId: organization.id,
                  organizationName: organization.name,
                }))
              }
              onLogoChange={(id) => change("organizationLogoFileId", id)}
              onLogoBusyChange={onLogoBusyChange}
              supportingFile={file}
              savedSupportingFileName={fileName}
              onRemoveSavedSupporting={onFileRemove}
              onSupportingChange={onFileChange}
              field={(name, label, props) =>
                field(
                  name as keyof Omit<SetupOrganization, "requestLocation">,
                  label,
                  props
                )
              }
              districts={districts.data ?? []}
              countries={countries.data ?? []}
              onLocationChange={changeLocation}
              organizationTypes={options.data.types}
              disabled={disabled}
              showSupportingDocument={data.account.permissions.includes(
                "files.upload"
              )}
              organizationLabel="Organization / Institution"
              allowExistingOrganization={!requestOnly}
            />
          )}
          {value.mode === "request" && (
            <QueryState
              error={countries.error ?? districts.error}
              retry={() => {
                void countries.refetch()
                void districts.refetch()
              }}
            />
          )}
        </QueryState>
      )}
      {errors.organizationId && (
        <p role="alert" className="text-sm text-destructive">
          {errors.organizationId}
        </p>
      )}
      {!requestOnly &&
        !existingMembership &&
        value.mode === "existing" &&
        value.organizationId && (
          <div className="space-y-2">
            <Label id="membership-message-label" htmlFor="membership-message">
              Message to the reviewer{" "}
              <span className="text-muted-foreground">(optional)</span>
            </Label>
            <p className="text-sm text-muted-foreground">
              Introduce yourself and share why you would like to join. If the
              request needs review, the reviewer will see this message.
            </p>
            <ReviewReasonEditor
              value={value.applicationMessageHtml}
              onChange={(applicationMessageHtml) =>
                change("applicationMessageHtml", applicationMessageHtml)
              }
              id="membership-message"
              errorId="membership-message-error"
              invalid={Boolean(errors.applicationMessageHtml)}
              required={false}
              disabled={disabled}
              placeholder="Write a short message for the reviewer…"
            />
            {errors.applicationMessageHtml && (
              <p
                id="membership-message-error"
                role="alert"
                className="text-sm text-destructive"
              >
                {errors.applicationMessageHtml}
              </p>
            )}
          </div>
        )}
      {!requestOnly && value.mode !== "independent" && !data.membership && (
        <Button
          type="button"
          variant="outline"
          disabled={disabled}
          onClick={() =>
            onChange((current) => ({ ...current, mode: "independent" }))
          }
        >
          Continue without an Organization / Institution
        </Button>
      )}
    </div>
  )
}
