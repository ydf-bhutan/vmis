import { Footer } from "@/components/footer"
import { CoordinatorsDirectory } from "@/features/coordinators/components/coordinators-directory"
import { BhutanMap } from "@/features/dzongkhags/components/bhutan-map"
import { AboutYviaSection } from "@/features/landing/components/about-yvia-section"
import { ClosingCtaSection } from "@/features/landing/components/closing-cta-section"
import { GetInvolvedSection } from "@/features/landing/components/get-involved-section"
import { HeroSection } from "@/features/landing/components/hero-section"
import { ProgrammesSection } from "@/features/landing/components/programmes-section"
import { ScrollingTestimonialsSection } from "@/features/landing/components/scrolling-testimonials-section"
import { UpcomingEventsSection } from "@/features/landing/components/upcoming-events-section"
import { YdfSection } from "@/features/landing/components/ydf-section"

export default function Page() {
  return (
    <>
      <main>
        <HeroSection />
        <UpcomingEventsSection />
        <BhutanMap />
        <AboutYviaSection />
        <ProgrammesSection />
        <GetInvolvedSection />
        <YdfSection />
        <ScrollingTestimonialsSection />
        <CoordinatorsDirectory featured />
        <ClosingCtaSection />
      </main>
      <Footer />
    </>
  )
}
