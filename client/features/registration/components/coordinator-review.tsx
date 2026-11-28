import { registrationStatusLabel } from "@/features/organizations/types/details"
import { Badge } from "@/components/ui/badge"
import type {
  ApplicationDocuments,
  CoordinatorDraft,
  CoordinatorKind,
} from "@/features/registration/types/coordinator-application"
export function CoordinatorReview({
  kind,
  draft,
  documents,
  requestOrganization,
  districtName,
  organizationTypeName,
  countryName,
  qualificationName,
  savedDocumentNames = {},
}: {
  kind: CoordinatorKind
  draft: CoordinatorDraft
  documents: ApplicationDocuments
  requestOrganization: boolean
  districtName: string
  organizationTypeName: string
  countryName: string
  qualificationName: string
  savedDocumentNames?: Partial<Record<keyof ApplicationDocuments, string>>
}) {
  const rows = [
    [
      "Application",
      kind === "cluster" ? "Cluster Coordinator" : "Dzongkhag Coordinator",
    ],
    [
      "Name",
      [draft.firstName, draft.middleName, draft.lastName]
        .map((name) => name.trim())
        .filter(Boolean)
        .join(" "),
    ],
    ["Email", draft.email],
    ["Phone", draft.phone],
    ["Gender", draft.gender],
    ["Date of birth", draft.dateOfBirth],
    ["Marital status", draft.maritalStatus],
    ["Qualification", qualificationName],
    ["Designation", draft.designation],
    ...(kind === "dzongkhag"
      ? [["Dzongkhag to coordinate", districtName]]
      : []),
    ...(kind === "cluster"
      ? [
          ["Organization / Institution", draft.organizationName],
          [
            "Organization / Institution affiliation",
            draft.organizationAffiliationConfirmed
              ? "Confirmed by applicant"
              : "Not indicated",
          ],
          ...(requestOrganization
            ? [
                ["Organization / Institution type", organizationTypeName],
                [
                  "Organization / Institution address",
                  [countryName, districtName].filter(Boolean).join(" / "),
                ],
                ["Contact email", draft.organizationEmail],
                ["Contact number", draft.organizationPhone],
                [
                  "Organization / Institution acronym",
                  draft.organizationAcronym,
                ],
                [
                  "Year of establishment",
                  draft.organizationYearOfEstablishment,
                ],
                ["Website", draft.organizationWebsite],
                ["Vision", draft.organizationVision],
                ["Mission", draft.organizationMission],
                [
                  "Registration status",
                  registrationStatusLabel(draft.registrationStatus),
                ],
                ...(draft.registrationStatus === "EXEMPT"
                  ? [
                      [
                        "Reason registration is not required",
                        draft.registrationExemptionReason,
                      ],
                    ]
                  : []),
              ]
            : []),
        ]
      : []),
    ["Reason", draft.reason],
    ...(requestOrganization && draft.registrationStatus === "REGISTERED"
      ? [
          [
            "Registration certificate",
            documents.organizationSupporting?.name ??
              savedDocumentNames.organizationSupporting,
          ],
        ]
      : []),
    [
      "Expression of interest / appointment letter",
      documents.expressionOfInterest?.name ??
        savedDocumentNames.expressionOfInterest,
    ],
    [
      "PSEA certificate",
      documents.pseaCertificate?.name ?? savedDocumentNames.pseaCertificate,
    ],
  ]
  return (
    <div className="space-y-5">
      <section aria-labelledby="coordinator-review-summary">
        <h3 id="coordinator-review-summary" className="font-semibold">
          Application summary
        </h3>
        <dl className="mt-4 grid gap-x-8 gap-y-5 sm:grid-cols-2">
          {rows
            .filter(([, value]) => value)
            .map(([label, value]) => (
              <div key={label} className="min-w-0 space-y-1">
                <dt className="text-sm text-muted-foreground">{label}</dt>
                <dd className="text-sm break-words whitespace-pre-wrap">
                  {value}
                </dd>
              </div>
            ))}
        </dl>
      </section>
      <section
        aria-labelledby="coordinator-review-next-steps"
        className="space-y-2 border-t pt-5"
      >
        <div className="flex flex-wrap items-center gap-2">
          <h3 id="coordinator-review-next-steps" className="font-semibold">
            What happens next
          </h3>
          <Badge variant="outline">Appointment after approval</Badge>
        </div>
        <p className="max-w-3xl text-sm leading-6 text-muted-foreground">
          Submitting sends your application for review. Coordinator access is
          granted only after approval
          {requestOrganization
            ? ", and the related Organization / Institution request must be approved separately"
            : ""}
          .
        </p>
      </section>
    </div>
  )
}
