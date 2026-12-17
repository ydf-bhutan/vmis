import { Footer } from "@/components/footer"
import {
  defaultPublicResourceFilters,
  listPublicResources,
} from "@/features/resources/api/public-resources-api"
import { ResourcesHero } from "@/features/resources/components/resources-hero"
import { ResourcesLibrary } from "@/features/resources/components/resources-library"
import { publicPageFont } from "@/features/landing/public-page-font"
import styles from "@/features/landing/public-page.module.css"
import { publicMetadata } from "@/lib/seo/metadata"
import { loadPublicPageData } from "@/lib/seo/public-page-data"

export const metadata = publicMetadata(
  "/resources",
  "Volunteer Resources & Learning | Y-VIA",
  "Browse Y-VIA guidance, programme documents, safeguarding resources and learning materials for volunteers and coordinators in Bhutan."
)

export default async function ResourcesPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string | string[] }>
}) {
  const { q } = await searchParams
  const initialSearch = (typeof q === "string" ? q : "").slice(0, 100)
  const initialResources = await loadPublicPageData((signal) =>
    listPublicResources(
      { ...defaultPublicResourceFilters, search: initialSearch.trim() },
      1,
      signal
    )
  )
  return (
    <>
      <main className={`${publicPageFont.variable} ${styles.publicPage}`}>
        <ResourcesHero />
        <ResourcesLibrary
          initialSearch={initialSearch}
          initialResources={initialResources}
        />
      </main>
      <Footer />
    </>
  )
}
