import { CertificateRequestsPage } from "@/features/events/pages/certificate-requests-page"

export default async function Page({
  params,
}: PageProps<"/dashboard/certificate-requests/[id]">) {
  const { id } = await params
  return <CertificateRequestsPage id={id} />
}
