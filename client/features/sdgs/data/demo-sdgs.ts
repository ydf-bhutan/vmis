import type { Sdg } from "@/features/sdgs/types/sdg"

const goals = [
  [
    "No Poverty",
    "End poverty in all its forms and ensure everyone has access to basic resources and opportunities.",
  ],
  [
    "Zero Hunger",
    "End hunger, improve food security and nutrition, and promote sustainable agriculture.",
  ],
  [
    "Good Health and Well-being",
    "Ensure healthy lives and promote physical and mental well-being for people of all ages.",
  ],
  [
    "Quality Education",
    "Ensure inclusive, equitable, and quality education and promote lifelong learning opportunities.",
  ],
  [
    "Gender Equality",
    "Achieve gender equality and empower women and girls by eliminating discrimination and inequality.",
  ],
  [
    "Clean Water and Sanitation",
    "Ensure everyone has access to clean water, sanitation, and sustainable water management.",
  ],
]

export const demoSdgs: Sdg[] = goals.map(([name, description], index) => ({
  id: `sdg-${index + 1}`,
  number: index + 1,
  name,
  description,
  descriptionHtml: `<p>${description}</p>`,
}))
