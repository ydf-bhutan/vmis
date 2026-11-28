import { CatalogFormPage } from "@/features/catalog-management/pages/catalog-form-page"

export default async function Page({
  params,
}: {
  params: Promise<{ recordId: string }>
}) {
  const { recordId } = await params
  return <CatalogFormPage kind="occupations" recordId={recordId} />
}
