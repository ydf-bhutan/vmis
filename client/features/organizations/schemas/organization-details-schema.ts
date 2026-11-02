import { z } from "zod"
import {
  phoneCountries,
  registrationPhoneError,
} from "@/features/registration/lib/phone"
import type { CountryCode } from "libphonenumber-js/max"

export const optionalOrganizationText = (max: number) =>
  z
    .string()
    .trim()
    .max(max, `Use no more than ${max.toLocaleString()} characters.`)
    .refine(
      (value) => !value.includes("\0"),
      "Remove invalid characters from this field."
    )

export const websiteSchema = optionalOrganizationText(2048).refine((value) => {
  if (!value) return true
  try {
    const url = new URL(value)
    return (
      ["http:", "https:"].includes(url.protocol) &&
      !url.username &&
      !url.password &&
      !/\s/.test(value)
    )
  } catch {
    return false
  }
}, "Enter a full http:// or https:// website link without login details.")

const detailsShape = {
  organizationYearOfEstablishment: z
    .string()
    .trim()
    .refine(
      (value) =>
        !value ||
        (/^\d{4}$/.test(value) &&
          Number(value) >= 1000 &&
          Number(value) <= new Date().getUTCFullYear()),
      "Enter an establishment year from 1000 through the current year."
    ),
  organizationAcronym: optionalOrganizationText(50),
  organizationWebsite: websiteSchema,
  organizationVision: optionalOrganizationText(10000),
  organizationMission: optionalOrganizationText(10000),
  registrationStatus: z
    .string()
    .refine(
      (value) => ["REGISTERED", "NOT_REGISTERED", "EXEMPT"].includes(value),
      "Select the registration status."
    ),
  registrationExemptionReason: z.string(),
  referenceNumber: z.string(),
}

function registrationRules(
  value: {
    registrationStatus: string
    registrationExemptionReason: string
    referenceNumber: string
  },
  context: z.RefinementCtx
) {
  if (value.registrationStatus === "EXEMPT") {
    const result = optionalOrganizationText(1000)
      .min(1, "Explain why registration is not required.")
      .safeParse(value.registrationExemptionReason)
    if (!result.success)
      for (const issue of result.error.issues)
        context.addIssue({
          code: "custom",
          path: ["registrationExemptionReason"],
          message: issue.message,
        })
  }
  if (value.registrationStatus === "REGISTERED") {
    const result = optionalOrganizationText(100).safeParse(
      value.referenceNumber
    )
    if (!result.success)
      for (const issue of result.error.issues)
        context.addIssue({
          code: "custom",
          path: ["referenceNumber"],
          message: issue.message,
        })
  }
}

export const organizationDetailsSchema = z
  .object(detailsShape)
  .superRefine(registrationRules)

export const organizationRequestFieldsSchema = z
  .object({
    ...detailsShape,
    organizationName: optionalOrganizationText(255).min(
      1,
      "Enter the Organization / Institution name."
    ),
    organizationType: z.uuid("Select an Organization / Institution type."),
    organizationEmail: z
      .string()
      .trim()
      .max(255)
      .refine(
        (value) => !value || z.email().safeParse(value).success,
        "Enter a valid contact email."
      ),
    organizationPhone: z
      .string()
      .trim()
      .max(30, "Use no more than 30 characters."),
    organizationPhoneCountry: z.string(),
  })
  .superRefine(registrationRules)
  .superRefine((value, context) => {
    if (value.organizationPhone) {
      const message = phoneCountries.some(
        ({ country }) => country === value.organizationPhoneCountry
      )
        ? registrationPhoneError(
            value.organizationPhone,
            value.organizationPhoneCountry as CountryCode
          )
        : "Select a valid phone country calling code."
      if (message)
        context.addIssue({
          code: "custom",
          path: ["organizationPhone"],
          message,
        })
    }
  })

export function organizationCertificateErrors(
  status: string,
  file: File | null,
  retained?: unknown
): Record<string, string> {
  if (status !== "REGISTERED") return {}
  const evidence = z
    .object({
      available: z
        .boolean()
        .refine(Boolean, "Upload the registration certificate."),
      file: z.custom<File | null>(
        (value) =>
          value === null ||
          (typeof File !== "undefined" && value instanceof File)
      ),
    })
    .superRefine((value, context) => {
      if (
        value.file &&
        (!value.file.size ||
          value.file.size > 10 * 1024 * 1024 ||
          !/\.pdf$/i.test(value.file.name) ||
          (value.file.type && value.file.type !== "application/pdf"))
      )
        context.addIssue({
          code: "custom",
          path: ["file"],
          message: "Choose a PDF registration certificate up to 10 MB.",
        })
    })
    .safeParse({ available: Boolean(file || retained), file })
  return evidence.success
    ? {}
    : { registrationCertificate: evidence.error.issues[0].message }
}
