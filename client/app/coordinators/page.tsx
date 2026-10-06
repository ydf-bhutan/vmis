import type { Metadata } from "next"

import { Footer } from "@/components/footer"
import { CoordinatorsDirectory } from "@/features/coordinators/components/coordinators-directory"
import { CoordinatorsHero } from "@/features/coordinators/components/coordinators-hero"

export const metadata: Metadata = {
  title: "Our Coordinators | Y-VIA",
  description:
    "Meet the coordinators who support Y-VIA volunteers and community action across Bhutan.",
}

export default function CoordinatorsPage() {
  return (
    <>
      <main>
        <CoordinatorsHero />
        <CoordinatorsDirectory />
      </main>
      <Footer />
    </>
  )
}
