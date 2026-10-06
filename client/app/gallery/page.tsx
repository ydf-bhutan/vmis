import type { Metadata } from "next"

import { Footer } from "@/components/footer"
import { GalleryHero } from "@/features/gallery/components/gallery-hero"
import { GalleryWall } from "@/features/gallery/components/gallery-wall"

export const metadata: Metadata = {
  title: "Gallery | Y-VIA",
  description:
    "Explore moments of youth volunteerism, learning and community action from Y-VIA across Bhutan.",
}

export default function GalleryPage() {
  return (
    <>
      <main>
        <GalleryHero />
        <GalleryWall />
      </main>
      <Footer />
    </>
  )
}
