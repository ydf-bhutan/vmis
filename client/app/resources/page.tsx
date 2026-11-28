import type { Metadata } from "next"

import { Footer } from "@/components/footer"
import { ResourcesHero } from "@/features/resources/components/resources-hero"
import { ResourcesLibrary } from "@/features/resources/components/resources-library"

export const metadata: Metadata = {
  title: "Resources & Learning | Y-VIA",
  description:
    "Find Y-VIA guidance, programme documents and safeguarding resources for volunteers and coordinators.",
}

export default function ResourcesPage() {
  return (
    <>
      <main>
        <ResourcesHero />
        <ResourcesLibrary />
      </main>
      <Footer />
    </>
  )
}
