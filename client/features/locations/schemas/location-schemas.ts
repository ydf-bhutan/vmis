import { CATALOG_NAME_MAX_LENGTH } from "@/features/catalog-management/lib/catalog-limits"
import { z } from "zod"
import { locationCategories } from "@/features/locations/types"

const optionalText = (max: number) =>
  z
    .string()
    .trim()
    .max(max)
    .transform((value) => value || null)
const name = (max: number) => z.string().trim().min(1, "Enter a name.").max(max)
const uuid = z.string().uuid("Select a valid record.")
const integer = (min: number, max: number) =>
  z
    .union([
      z.number(),
      z
        .string()
        .trim()
        .regex(/^-?\d+$/, "Enter a whole number.")
        .transform(Number),
    ])
    .pipe(z.number().int().min(min).max(max))
const coordinate = (min: number, max: number) =>
  z
    .string()
    .trim()
    .refine(
      (value) => !value || /^[+-]?(?:\d+(?:\.\d{0,6})?|\.\d{1,6})$/.test(value),
      "Use a number with at most six decimal places."
    )
    .transform((value) => (value ? Number(value) : null))
    .refine(
      (value) =>
        value === null ||
        (Number.isFinite(value) && value >= min && value <= max),
      `Enter a value between ${min} and ${max}.`
    )
export const countrySchema = z.object({
  name: name(CATALOG_NAME_MAX_LENGTH),
  official_name: optionalText(CATALOG_NAME_MAX_LENGTH),
  iso2: z
    .string()
    .trim()
    .toUpperCase()
    .regex(/^[A-Z]{2}$/, "ISO 2 must contain exactly two letters."),
  iso3: z
    .string()
    .trim()
    .toUpperCase()
    .regex(/^[A-Z]{3}$/, "ISO 3 must contain exactly three letters."),
  numeric_code: z
    .string()
    .trim()
    .refine(
      (value) => !value || /^\d{3}$/.test(value),
      "Numeric code must contain three digits."
    )
    .transform((value) => value || null),
  structured_locations_enabled: z.boolean(),
  is_active: z.boolean(),
})
export const locationTypeSchema = z.object({
  country_id: uuid,
  name: name(CATALOG_NAME_MAX_LENGTH),
  code: z
    .string()
    .trim()
    .toUpperCase()
    .min(1)
    .max(50)
    .regex(
      /^[A-Z][A-Z0-9_]*$/,
      "Start with a letter; use letters, numbers and underscores."
    ),
  category: z.enum(locationCategories),
  level_order: integer(1, 32767),
  is_required: z.boolean(),
  sort_order: integer(-2147483648, 2147483647),
  is_active: z.boolean(),
})
export const locationSchema = z.object({
  country_id: uuid,
  location_type_id: uuid,
  parent_id: uuid.nullable(),
  name: name(CATALOG_NAME_MAX_LENGTH),
  local_name: optionalText(CATALOG_NAME_MAX_LENGTH),
  latitude: coordinate(-90, 90),
  longitude: coordinate(-180, 180),
  sort_order: integer(-2147483648, 2147483647),
  is_active: z.boolean(),
})
export const locationMoveSchema = z.object({ parent_id: uuid.nullable() })
export const parentRuleSchema = z
  .object({ parent_type_id: uuid, child_type_id: uuid })
  .refine((data) => data.parent_type_id !== data.child_type_id, {
    path: ["child_type_id"],
    message: "Choose a different child type.",
  })
