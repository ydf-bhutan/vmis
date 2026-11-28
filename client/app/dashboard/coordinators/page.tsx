import { CoordinatorsPage } from "@/features/coordinators/pages/coordinators-page"
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ tab?: string }>
}) {
  const query = await searchParams
  return (
    <CoordinatorsPage
      showPublicDirectory={query.tab === "public-directory"}
      showShortlists={query.tab === "shortlists"}
    />
  )
}
