import { VolunteerTermFormPage } from "@/features/volunteer-terms/pages/volunteer-term-form-page"

export default async function Page({ params }: { params: Promise<{ termId: string }> }) {
  const { termId } = await params
  return <VolunteerTermFormPage termId={termId} />
}
