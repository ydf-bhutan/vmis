import { PublicProfileEditorPage } from "@/features/public-coordinators/pages/profile-editor-page"

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>
  searchParams: Promise<{ preview?: string }>
}) {
  const [{ id }, query] = await Promise.all([params, searchParams])
  return <PublicProfileEditorPage id={id} preview={query.preview === "1"} />
}
