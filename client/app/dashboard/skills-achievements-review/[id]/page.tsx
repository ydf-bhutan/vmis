import { PortfolioRecordDetailPage } from "@/features/portfolio-records/pages/record-detail-page"
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  const { id } = await params
  return <PortfolioRecordDetailPage id={id} staff />
}
