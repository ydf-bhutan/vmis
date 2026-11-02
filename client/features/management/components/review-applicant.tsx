import {
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
} from "@/components/ui/accordion"
import type { ReviewApplicant } from "@/features/volunteers/types/volunteer"
import { DetailFields } from "./workflow-ui"
import { workflowLabel } from "../lib/workflow"

export function ReviewApplicantDetails({
  applicant,
  showIdentity = true,
  showHeading = true,
  disclosure = false,
}: {
  applicant: ReviewApplicant
  showIdentity?: boolean
  showHeading?: boolean
  disclosure?: boolean
}) {
  const profile = applicant.profile
  const programme = applicant.volunteering
  const name =
    [applicant.first_name, applicant.middle_name, applicant.last_name]
      .filter(Boolean)
      .join(" ") || applicant.username
  const fullDetails = (
    <DetailFields
      surface={disclosure ? "plain" : "card"}
      fields={[
        ...(showIdentity
          ? ([
              ["Full name", name],
              ["Email", applicant.email],
            ] as [string, string][])
          : []),
        ["Username", applicant.username],
        ["Phone", profile?.phone],
        ["Date of birth", profile?.date_of_birth],
        ["Gender", profile?.gender],
        ["Account status", workflowLabel(applicant.account_status)],
        ["Email verified", applicant.eligibility.email_verified ? "Yes" : "No"],
        ["Country", applicant.country_name],
        [
          "Current address",
          [...applicant.address_path, profile?.address_text]
            .filter(Boolean)
            .join(", ") || "Not provided",
        ],
        ["Marital status", profile?.marital_status],
        ["Bio", profile?.bio],
        ["Qualification", programme?.qualification],
        ["Education details", programme?.education_details],
        ["Volunteer term", programme?.volunteer_term],
        ["Skills", programme?.skills.join(", ")],
        ["Interests", programme?.interests.join(", ")],
      ]}
    />
  )
  if (disclosure)
    return (
      <Accordion className="rounded-xl border bg-card px-4">
        <AccordionItem value="profile">
          <AccordionTrigger>View full applicant profile</AccordionTrigger>
          <AccordionContent>{fullDetails}</AccordionContent>
        </AccordionItem>
      </Accordion>
    )
  return (
    <section className="space-y-4">
      {showHeading && (
        <h2 className="text-base font-semibold">Applicant details</h2>
      )}
      {fullDetails}
    </section>
  )
}
