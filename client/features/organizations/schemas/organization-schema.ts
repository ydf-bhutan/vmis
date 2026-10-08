import { z } from "zod"
const optionalText = (max: number) => z.string().trim().max(max).nullable()
export const organizationSchema = z.object({
  name: z.string().trim().min(1, "Enter an organization name.").max(255),
  organization_type_id: z.uuid("Select an organization type."),
  registration_number: optionalText(100),
  email: z.email("Enter a valid email address.").max(255).nullable(),
  phone: optionalText(30),
  location_id: z.uuid().nullable(),
  country_id: z.uuid().nullable().default(null),
  address_text: optionalText(2000),
  latitude: z.number().min(-90).max(90).nullable(),
  longitude: z.number().min(-180).max(180).nullable(),
})
export type OrganizationInput = z.infer<typeof organizationSchema>
