import { Footer } from "@/components/footer"
import localFont from "next/font/local"
import { BhutanMap } from "@/features/dzongkhags/components/bhutan-map"
import { AboutYviaSection } from "@/features/landing/components/about-yvia-section"
import { ClosingCtaSection } from "@/features/landing/components/closing-cta-section"
import { CoordinatorsSection } from "@/features/landing/components/coordinators-section"
import { GetInvolvedSection } from "@/features/landing/components/get-involved-section"
import { HeroSection } from "@/features/landing/components/hero-section"
import { ProgrammesSection } from "@/features/landing/components/programmes-section"
import { ScrollingTestimonialsSection } from "@/features/landing/components/scrolling-testimonials-section"
import { UpcomingEventsSection } from "@/features/landing/components/upcoming-events-section"
import { YdfSection } from "@/features/landing/components/ydf-section"
import { RoyalGuidanceSection } from "@/features/landing/components/royal-guidance-section"
import styles from "./page.module.css"

const lora = localFont({
  src: "../node_modules/@fontsource-variable/lora/files/lora-latin-wght-normal.woff2",
  weight: "400 700",
  variable: "--font-home-heading",
  display: "swap",
})

export default function Page() {
  return (
    <>
      <main className={`${lora.variable} ${styles.home}`}>
        <HeroSection />
        <RoyalGuidanceSection />
        <UpcomingEventsSection />
        <BhutanMap />
        <AboutYviaSection />
        <ProgrammesSection />
        <GetInvolvedSection />
        <YdfSection />
        <ScrollingTestimonialsSection />
        <CoordinatorsSection />
        <ClosingCtaSection />
      </main>
      <Footer />
    </>
  )
}
