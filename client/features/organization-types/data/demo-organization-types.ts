import type { OrganizationType } from "@/features/organization-types/types/organization-type"

const types = [
  ["School", "Primary and secondary educational institutions."],
  ["College", "Tertiary institutions offering diploma and degree programmes."],
  ["University", "Higher education and research institutions."],
  ["Training Institute", "Vocational and professional training institutions."],
  ["Government Agency", "Public-sector ministries, departments and agencies."],
  ["NGO / CSO", "Non-profit and civil society organizations."],
]

export const demoOrganizationTypes: OrganizationType[] = types.map(
  ([name, description], index) => ({
    id: `organization-type-${index + 1}`,
    number: index + 1,
    name,
    description,
    descriptionHtml: `<p>${description}</p>`,
    active: true,
  })
)
