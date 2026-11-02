import { PortfolioSubmissionPage } from "@/features/portfolio-records/pages/submission-page"
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  const { id } = await params
  return <PortfolioSubmissionPage id={id} />
}
