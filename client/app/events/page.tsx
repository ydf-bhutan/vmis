import type { Metadata } from "next"

import { Footer } from "@/components/footer"
import { UpcomingEventsSection } from "@/features/landing/components/upcoming-events-section"
import { publicPageFont } from "@/features/landing/public-page-font"
import styles from "@/features/landing/public-page.module.css"

export const metadata: Metadata = {
  title: "Volunteer events | Y-VIA",
  description: "Explore upcoming Y-VIA volunteer events.",
}

export default function EventsPage() {
  return (
    <>
      <main className={`${publicPageFont.variable} ${styles.publicPage}`}>
        <section
          aria-labelledby="events-page-title"
          className="-mt-20 bg-[#fff7ec] px-4 pt-36 pb-16 text-[#29231d] sm:px-6 sm:pt-40 sm:pb-20 lg:px-8"
        >
          <div className="mx-auto max-w-4xl text-center">
            <p className="text-sm font-medium text-[#765331]">
              Volunteer opportunities
            </p>
            <h1
              id="events-page-title"
              className="mt-4 text-4xl leading-tight font-semibold sm:text-5xl lg:text-[3.5rem]"
            >
              Upcoming volunteer events
            </h1>
            <p className="mx-auto mt-5 max-w-2xl text-base leading-7 text-[#50473d] sm:text-lg sm:leading-8">
              Explore what’s coming up. Sign in to check your eligibility and
              register.
            </p>
          </div>
        </section>
        <UpcomingEventsSection directory />
      </main>
      <Footer />
    </>
  )
}
