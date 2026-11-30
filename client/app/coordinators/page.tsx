import type { Metadata } from "next"

import { Footer } from "@/components/footer"
import { CoordinatorsDirectory } from "@/features/coordinators/components/coordinators-directory"
import { CoordinatorsHero } from "@/features/coordinators/components/coordinators-hero"
import { publicPageFont } from "@/features/landing/public-page-font"
import styles from "@/features/landing/public-page.module.css"

export const metadata: Metadata = {
  title: "Our Coordinators | Y-VIA",
  description:
    "Meet the coordinators who support Y-VIA volunteers and community action across Bhutan.",
}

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
