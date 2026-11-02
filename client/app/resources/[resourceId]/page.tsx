import type { Metadata } from "next"
import { Footer } from "@/components/footer"
import { PublicResourcePage } from "@/features/resources/pages/public-resource-page"

export const metadata: Metadata = {
  title: "Resource | Y-VIA",
  description: "View public Y-VIA documents and learning materials.",
}

export default async function Page({
  params,
}: {
  params: Promise<{ resourceId: string }>
}) {
  const { resourceId } = await params
  return (
    <>
      <PublicResourcePage resourceId={resourceId} />
      <Footer />
    </>
  )
}
