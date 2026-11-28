import { ShortlistDetailsPage } from "@/features/volunteer-shortlisting/pages/shortlist-details-page"

export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  const { id } = await params
  return <ShortlistDetailsPage id={id} kind="coordinator" />
}
