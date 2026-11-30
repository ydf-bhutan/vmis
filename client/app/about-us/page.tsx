import type { Metadata } from "next"
import localFont from "next/font/local"

import { Footer } from "@/components/footer"
import { AboutHero } from "@/features/about/components/about-hero"
import { StorySection } from "@/features/about/components/story-section"
import { GuidanceSection } from "@/features/about/components/guidance-section"
import { PurposeSection } from "@/features/about/components/purpose-section"
import { ObjectivesSection } from "@/features/about/components/objectives-section"
import { ValuesSection } from "@/features/about/components/values-section"
import { ActionAreasSection } from "@/features/about/components/action-areas-section"
import { AboutProgrammesSection } from "@/features/about/components/about-programmes-section"
import { OrganizationSection } from "@/features/about/components/organization-section"
import { ProjectApproachSection } from "@/features/about/components/project-approach-section"
import { WhyJoinSection } from "@/features/about/components/why-join-section"
import { AboutJoinSection } from "@/features/about/components/about-join-section"
import styles from "./page.module.css"

const lora = localFont({
  src: "../../node_modules/@fontsource-variable/lora/files/lora-latin-wght-normal.woff2",
  weight: "400 700",
  variable: "--font-about-heading",
  display: "swap",
})

export const metadata: Metadata = {
  title: "About Y-VIA | Young Volunteers In Action",
  description:
    "Discover Y-VIA’s story, vision, mission, values and programmes, and learn how volunteers and coordinators contribute across Bhutan.",
}

export default function AboutUsPage() {
  return (
    <>
      <main className={`${lora.variable} ${styles.about}`}>
        <AboutHero />
        <StorySection />
        <GuidanceSection />
        <PurposeSection />
        <ObjectivesSection />
        <ValuesSection />
        <ActionAreasSection />
        <AboutProgrammesSection />
        <OrganizationSection />
        <ProjectApproachSection />
        <WhyJoinSection />
        <AboutJoinSection />
      </main>
      <Footer />
    </>
  )
}
