import { z } from "zod"
import {
  websiteSchema,
  optionalOrganizationText,
} from "./organization-details-schema"
import { isValidRegistrationPhone } from "@/features/registration/lib/phone"
const optionalText = (max: number) => optionalOrganizationText(max).nullable()
export const organizationMetadataSchema = z.object({
  name: optionalOrganizationText(255).min(
    1,
    "Enter an Organization / Institution name."
  ),
  organization_type_id: z.uuid("Select an organization / institution type."),
  registration_number: optionalText(100),
  year_of_establishment: z
    .number()
    .int()
    .min(1000)
    .max(new Date().getUTCFullYear())
    .nullable(),
  acronym: optionalText(50),
  website_url: websiteSchema.min(1).nullable(),
  vision: optionalText(10000),
  mission: optionalText(10000),
  registration_status: z.enum(["REGISTERED", "NOT_REGISTERED", "EXEMPT"]),
  registration_exemption_reason: optionalText(1000),
  registration_certificate_file_id: z.uuid().nullable(),
  email: z.email("Enter a valid email address.").max(255).nullable(),
  phone: optionalText(30).refine(
    (value) => value === null || isValidRegistrationPhone(value),
    "Enter a valid phone number with its country calling code."
  ),
  location_id: z.uuid().nullable(),
  country_id: z.uuid().nullable().default(null),
  logo_file_id: z.uuid().nullable().default(null),
  latitude: z.number().min(-90).max(90).nullable(),
  longitude: z.number().min(-180).max(180).nullable(),
})
export const organizationSchema = organizationMetadataSchema.superRefine(
  (value, context) => {
    if (
      value.registration_status === "REGISTERED" &&
      !value.registration_certificate_file_id
    )
      context.addIssue({
        code: "custom",
        path: ["registration_certificate_file_id"],
        message: "Upload the registration certificate.",
      })
    if (
      value.registration_status === "EXEMPT" &&
      !value.registration_exemption_reason?.trim()
    )
      context.addIssue({
        code: "custom",
        path: ["registration_exemption_reason"],
        message: "Explain why registration is not required.",
      })
    if (value.registration_status !== "REGISTERED") {
      if (value.registration_certificate_file_id)
        context.addIssue({
          code: "custom",
          path: ["registration_certificate_file_id"],
          message: "A certificate is only accepted for registered records.",
        })
      if (value.registration_number)
        context.addIssue({
          code: "custom",
          path: ["registration_number"],
          message:
            "A registration number is only accepted for registered records.",
        })
    }
    if (
      value.registration_status !== "EXEMPT" &&
      value.registration_exemption_reason
    )
      context.addIssue({
        code: "custom",
        path: ["registration_exemption_reason"],
        message:
          "An exemption reason is only accepted when registration is not required.",
      })
  }
)
export type OrganizationInput = z.infer<typeof organizationSchema>
