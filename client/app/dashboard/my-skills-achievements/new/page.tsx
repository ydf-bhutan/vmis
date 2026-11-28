import { PortfolioSubmissionPage } from "@/features/portfolio-records/pages/submission-page"
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ kind?: string }>
}) {
  const { kind } = await searchParams
  return (
    <PortfolioSubmissionPage
      kind={kind === "ACHIEVEMENT" ? "ACHIEVEMENT" : "SKILL"}
    />
  )
}
