"use client"

import type { ReactNode } from "react"
import type { RegistrationFieldProps } from "@/features/registration/components/registration-field"
import {
  registrationStatusOptions,
  type OrganizationDetailsDraft,
} from "../types/details"

type DetailField = (
  name: keyof OrganizationDetailsDraft,
  label: string,
  props?: Omit<RegistrationFieldProps, "name" | "label" | "value" | "onChange">
) => ReactNode

export function OrganizationProfileFields({
  field,
  registrationStatus,
}: {
  field: DetailField
  registrationStatus: string
}) {
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2">
        {field("organizationAcronym", "Organization / Institution acronym", {
          maxLength: 50,
          placeholder: "e.g., YDF",
        })}
        {field("organizationYearOfEstablishment", "Year of establishment", {
          maxLength: 4,
          inputMode: "numeric",
          placeholder: "YYYY",
        })}
      </div>
      {field("organizationWebsite", "Website link", {
        type: "url",
        maxLength: 2048,
        placeholder: "https://example.org",
      })}
      <div className="grid gap-4 sm:grid-cols-2">
        {field("organizationVision", "Vision", {
          type: "textarea",
          maxLength: 10000,
        })}
        {field("organizationMission", "Mission", {
          type: "textarea",
          maxLength: 10000,
        })}
      </div>
      <div className="space-y-4 border-t pt-5">
        {field("registrationStatus", "Registration status", {
          required: true,
          options: registrationStatusOptions,
          description:
            "Select whether the Organization / Institution is formally registered or registration is not required.",
        })}
        {registrationStatus === "REGISTERED" &&
          field("referenceNumber", "Registration number", { maxLength: 100 })}
        {registrationStatus === "EXEMPT" &&
          field(
            "registrationExemptionReason",
            "Why is registration not required?",
            {
              type: "textarea",
              required: true,
              maxLength: 1000,
              description:
                "For example, a government entity or public institution. Explain the basis so the reviewer can confirm it.",
            }
          )}
        {registrationStatus === "NOT_REGISTERED" && (
          <p className="text-sm text-muted-foreground">
            A registration certificate is not needed. Your request will still be
            reviewed.
          </p>
        )}
      </div>
    </>
  )
}
