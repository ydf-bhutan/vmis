import { Footer } from "@/components/footer"
import { CoordinatorsDirectory } from "@/features/coordinators/components/coordinators-directory"
import { CoordinatorsHero } from "@/features/coordinators/components/coordinators-hero"
import { publicPageFont } from "@/features/landing/public-page-font"
import styles from "@/features/landing/public-page.module.css"
import { publicMetadata } from "@/lib/seo/metadata"

export const metadata = publicMetadata(
  "/coordinators",
  "Volunteer Coordinators in Bhutan | Y-VIA",
  "Meet the coordinators who support Y-VIA volunteers and community action across Bhutan."
)

export default function CoordinatorsPage() {
  return (
    <>
      <main className={`${publicPageFont.variable} ${styles.publicPage}`}>
        <CoordinatorsHero />
        <CoordinatorsDirectory />
      </main>
      <Footer />
    </>
  )
}
