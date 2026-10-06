import type { GnhPillar } from "@/features/gnh-pillars/types/gnh-pillar"

const pillars = [
  ["Environmental Conservation", "Protect nature and natural resources."],
  ["Good Governance", "Promote transparent and accountable governance."],
  [
    "Preservation and Promotion of Culture",
    "Preserve Bhutan’s culture and traditions.",
  ],
  [
    "Sustainable Socio-economic Development",
    "Support balanced and sustainable development.",
  ],
]

export const demoGnhPillars: GnhPillar[] = pillars.map(
  ([name, description], index) => ({
    id: `gnh-pillar-${index + 1}`,
    number: index + 1,
    name,
    description,
    descriptionHtml: `<p>${description}</p>`,
  })
)
