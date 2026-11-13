import { PublicProfileEditorPage } from "@/features/public-coordinators/pages/profile-editor-page"
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>
  searchParams: Promise<{ preview?: string }>
}) {
  const { id } = await params
  const query = await searchParams
  return <PublicProfileEditorPage id={id} preview={query.preview === "1"} />
}
