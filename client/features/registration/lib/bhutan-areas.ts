// Bhutan addresses use Dzongkhag -> Gewog -> Chiwog in rural areas and
// Dzongkhag -> Thromde -> Demkhong in self-governing towns. Labels follow
// whichever branch applies, so city residents never see rural-only wording.

export const BHUTAN_JURISDICTION_TYPES = ["GEWOG", "THROMDE"] as const
export const BHUTAN_SUBDIVISION_TYPES = ["CHIWOG", "DEMKHONG"] as const

export function bhutanAreaLabels({
  hasThromde,
  thromdeSelected,
  jurisdictionSelected,
}: {
  hasThromde: boolean
  thromdeSelected: boolean
  jurisdictionSelected: boolean
}) {
  const jurisdiction = hasThromde ? "Gewog or Thromde" : "Gewog"
  if (thromdeSelected)
    return {
      jurisdiction,
      subdivision: "Demkhong",
      subdivisionPlural: "Demkhongs",
    }
  if (jurisdictionSelected || !hasThromde)
    return { jurisdiction, subdivision: "Chiwog", subdivisionPlural: "Chiwogs" }
  return {
    jurisdiction,
    subdivision: "Chiwog or Demkhong",
    subdivisionPlural: "Chiwogs or Demkhongs",
  }
}
