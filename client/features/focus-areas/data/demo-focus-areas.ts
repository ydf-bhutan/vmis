import type { FocusArea } from "@/features/focus-areas/types/focus-area"

const areas = [
  [
    "Environmental & Climate Action",
    "Protect nature and promote sustainability.",
  ],
  ["Education & Learning", "Support learning and skill development."],
  ["Health & Well-being", "Promote health and well-being."],
  ["Community Development", "Support stronger local communities."],
]

export const demoFocusAreas: FocusArea[] = areas.map(
  ([name, description], index) => ({
    id: `focus-area-${index + 1}`,
    number: index + 1,
    name,
    description,
    descriptionHtml: `<p>${description}</p>`,
  })
)
