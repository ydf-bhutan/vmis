import { QualificationFormPage } from "@/features/qualifications/pages/qualifications-page"

export default async function Page({
  params,
}: PageProps<"/dashboard/qualifications/[recordId]/edit">) {
  const { recordId } = await params
  return <QualificationFormPage recordId={recordId} />
}
