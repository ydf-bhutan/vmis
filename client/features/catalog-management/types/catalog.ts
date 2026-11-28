import { CATALOG_NAME_MAX_LENGTH } from "../lib/catalog-limits"

export type CatalogKind = "event-types" | "skills" | "occupations"

export type CatalogRecord = {
  id: string
  name: string
  description: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export type CatalogInput = Pick<CatalogRecord, "name" | "description">

export const catalogConfig = {
  "event-types": {
    singular: "Event Type",
    plural: "event types",
    title: "Event Type Management",
    permission: "event_types",
    maxNameLength: CATALOG_NAME_MAX_LENGTH,
    description: "Manage the types used to classify volunteer events.",
  },
  skills: {
    singular: "Skill",
    plural: "skills",
    title: "Skills Management",
    permission: "skills",
    maxNameLength: CATALOG_NAME_MAX_LENGTH,
    description: "Manage the catalog of volunteer skills.",
  },
  occupations: {
    singular: "Occupation",
    plural: "occupations",
    title: "Occupation Management",
    permission: "occupations",
    maxNameLength: CATALOG_NAME_MAX_LENGTH,
    description: "Manage the catalog of volunteer occupations.",
  },
} as const
