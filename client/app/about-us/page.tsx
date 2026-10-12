import type { Metadata } from "next"

import { Footer } from "@/components/footer"
import { AboutClosingCta } from "@/features/about/components/about-closing-cta"
import { AboutHero } from "@/features/about/components/about-hero"
import { AboutJoinSection } from "@/features/about/components/about-join-section"
import { AboutProgrammesSection } from "@/features/about/components/about-programmes-section"
import { AboutSectionNav } from "@/features/about/components/about-section-nav"
import { ActionAreasSection } from "@/features/about/components/action-areas-section"
import { GuidanceSection } from "@/features/about/components/guidance-section"
import { OrganizationSection } from "@/features/about/components/organization-section"
import { ProjectApproachSection } from "@/features/about/components/project-approach-section"
import { PurposeSection } from "@/features/about/components/purpose-section"
import { StorySection } from "@/features/about/components/story-section"
import { ValuesSection } from "@/features/about/components/values-section"

export const metadata: Metadata = {
  title: "About Y-VIA | Young Volunteers In Action",
  description:
    "Learn about Y-VIA's story, purpose, values and work supporting youth volunteerism and leadership across Bhutan.",
}

export default function AboutUsPage() {
  return (
    <>
      <main>
        <AboutHero />
        <AboutSectionNav />
        <StorySection />
        <GuidanceSection />
        <PurposeSection />
        <ValuesSection />
        <ActionAreasSection />
        <AboutProgrammesSection />
        <OrganizationSection />
        <AboutJoinSection />
        <AboutClosingCta />
        <ProjectApproachSection />
      </main>
      <Footer />
    </>
  )
}
