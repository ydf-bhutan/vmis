import { Badge } from "@/components/ui/badge"
import { Card, CardContent } from "@/components/ui/card"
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
}: {
  kind: CoordinatorKind
  draft: CoordinatorDraft
  documents: ApplicationDocuments
  requestOrganization: boolean
  districtName: string
  organizationTypeName: string
  countryName: string
  qualificationName: string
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
    ["Country", countryName],
    ["Designation", draft.designation],
    ["Dzongkhag", districtName],
    ...(kind === "cluster"
      ? [
          ["Organization", draft.organizationName],
          ...(requestOrganization
            ? [
                ["Organization type", organizationTypeName],
                ["Organization address", draft.organizationAddress],
                ["Contact email", draft.organizationEmail],
                ["Contact number", draft.organizationPhone],
                ["Reference number", draft.referenceNumber],
              ]
            : []),
        ]
      : []),
    ["Reason", draft.reason],
    ["Experience", draft.experience],
    ["Organization document", documents.organizationSupporting?.name],
    [
      "Expression of interest / appointment letter",
      documents.expressionOfInterest?.name,
    ],
    ["PSEA certificate", documents.pseaCertificate?.name],
  ]
  return (
    <div className="space-y-5">
      <Card>
        <CardContent>
          <dl className="grid gap-4 text-sm">
            {rows
              .filter(([, value]) => value)
              .map(([label, value]) => (
                <div
                  key={label}
                  className="grid gap-1 border-b pb-3 last:border-0 sm:grid-cols-[190px_minmax(0,1fr)]"
                >
                  <dt className="text-muted-foreground">{label}</dt>
                  <dd className="min-w-0 break-words whitespace-pre-wrap">
                    {value}
                  </dd>
                </div>
              ))}
          </dl>
        </CardContent>
      </Card>
      <Card>
        <CardContent>
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <p>Role and assignment</p>
            <Badge variant="outline">Granted after approval</Badge>
          </div>
          <p className="mt-4 text-xs leading-6 text-muted-foreground">
            Submitting creates a pending application. Coordinator privileges
            require approval
            {requestOrganization
              ? ", after the organization is separately approved"
              : ""}
            .
          </p>
        </CardContent>
      </Card>
    </div>
  )
}
