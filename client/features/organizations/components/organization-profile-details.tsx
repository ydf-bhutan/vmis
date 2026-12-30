"use client"

import {
  DetailFields,
  DocumentAction,
} from "@/features/management/components/workflow-ui"
import {
  registrationStatusLabel,
  type OrganizationDetails,
} from "../types/details"
import type { RelatedDetails } from "@/features/management/lib/workflow"

export function OrganizationProfileDetails({
  details,
  certificatePath,
}: {
  details: OrganizationDetails & Pick<RelatedDetails, "documents">
  certificatePath: string
}) {
  const website =
    details.website_url && /^https?:\/\//i.test(details.website_url)
      ? details.website_url
      : null
  return (
    <section className="space-y-5">
      <DetailFields
        surface="plain"
        fields={[
          ["Organization / Institution acronym", details.acronym],
          [
            "Year of establishment",
            details.year_of_establishment
              ? String(details.year_of_establishment)
              : null,
          ],
          [
            "Website",
            website ? (
              <a
                className="break-all text-primary underline underline-offset-4"
                href={website}
                target="_blank"
                rel="noopener noreferrer"
              >
                {website}
              </a>
            ) : null,
          ],
          [
            "Registration status",
            registrationStatusLabel(details.registration_status),
          ],
          ...(details.registration_status === "EXEMPT"
            ? [
                [
                  "Reason registration is not required",
                  details.registration_exemption_reason,
                ] as [string, string | null | undefined],
              ]
            : []),
        ]}
      />
      {(["vision", "mission"] as const).map(
        (key) =>
          details[key] && (
            <div key={key} className="space-y-1">
              <h3 className="text-sm font-medium">
                {key === "vision" ? "Vision" : "Mission"}
              </h3>
              <p className="text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
                {details[key]}
              </p>
            </div>
          )
      )}
      {details.registration_status === "REGISTERED" &&
        details.registration_certificate_file_id && (
          <DocumentAction
            metadataSurface="plain"
            document={
              details.documents?.[details.registration_certificate_file_id]
            }
            path={certificatePath}
            label="View registration certificate"
          />
        )}
    </section>
  )
}
