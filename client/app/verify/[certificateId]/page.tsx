import { CertificateVerificationPage } from "@/features/events/pages/certificate-verification-page"

export default async function Page({
  params,
}: {
  params: Promise<{ certificateId: string }>
}) {
  const { certificateId } = await params
  return <CertificateVerificationPage certificateId={certificateId} />
}
