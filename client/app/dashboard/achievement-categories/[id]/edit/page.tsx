import { AchievementCategoryFormPage } from "@/features/portfolio-records/pages/categories-page"
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  const { id } = await params
  return <AchievementCategoryFormPage id={id} />
}
