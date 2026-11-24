import { ShortlistFormPage } from "@/features/volunteer-shortlisting/pages/shortlist-form-page"

export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  const { id } = await params
  return <ShortlistFormPage id={id} kind="coordinator" />
}
