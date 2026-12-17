import type { Metadata } from "next"
import { notFound } from "next/navigation"
import { cache } from "react"

import { Footer } from "@/components/footer"
import { getPublicResource } from "@/features/resources/api/public-resources-api"
import { PublicResourcePage } from "@/features/resources/pages/public-resource-page"
import { richTextToPlainText } from "@/lib/description"
import { detailDescription, publicMetadata } from "@/lib/seo/metadata"
import { loadPublicDetail } from "@/lib/seo/public-page-data"

type ResourcePageProps = { params: Promise<{ resourceId: string }> }

const loadResource = cache((id: string) =>
  loadPublicDetail(id, getPublicResource)
)

export async function generateMetadata({
  params,
}: ResourcePageProps): Promise<Metadata> {
  const { resourceId } = await params
  const resource = await loadResource(resourceId)
  if (!resource) {
    return { title: "Resource | Y-VIA", robots: { index: false } }
  }
  return publicMetadata(
    `/resources/${resource.id}`,
    `${resource.name} | Y-VIA`,
    detailDescription(
      richTextToPlainText(resource.description),
      `Explore ${resource.name} in the Y-VIA resource library.`
    )
  )
}

export default async function Page({ params }: ResourcePageProps) {
  const { resourceId } = await params
  const resource = await loadResource(resourceId)
  if (resource === null) notFound()

  return (
    <>
      <PublicResourcePage resourceId={resourceId} initialResource={resource} />
      <Footer />
    </>
  )
}
