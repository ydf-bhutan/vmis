"use client"

import { useRef, useState } from "react"
import { motion, useInView } from "framer-motion"
import { Pause, Play } from "lucide-react"

import { useReducedMotionPreference } from "@/hooks/use-reduced-motion-preference"
import { Button } from "@/components/ui/button"
import { TestimonialColumn } from "@/components/ui/testimonial-v2"
import { scrollingTestimonials } from "@/features/landing/data/testimonials"

const columns = [0, 2, 4].map((offset) => [
  ...scrollingTestimonials.slice(offset),
  ...scrollingTestimonials.slice(0, offset),
])

export function ScrollingTestimonialsSection() {
  const sectionRef = useRef<HTMLElement>(null)
  const inView = useInView(sectionRef, { margin: "0px 0px -10% 0px" })
  const reducedMotion = useReducedMotionPreference()
  const [paused, setPaused] = useState(false)

  return (
    <section
      ref={sectionRef}
      id="testimonials"
      aria-labelledby="testimonials-heading"
      className="overflow-hidden px-4 py-16 text-foreground sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <motion.div
          initial={reducedMotion ? false : { opacity: 0, y: 24 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
          className="mx-auto max-w-2xl text-center"
        >
          <p className="inline-flex rounded-full border bg-white px-3 py-1 text-xs font-medium">
            Voices of Y-VIA
          </p>
          <h2
            id="testimonials-heading"
            className="mt-5 text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
          >
            Different journeys.
            <br />
            One spirit of service.
          </h2>
          <p className="mt-5 text-sm leading-7 text-[#625950] sm:text-base sm:leading-8">
            Hear from volunteers and coordinators about the people, ideas and
            support that shape their service through Y-VIA.
          </p>
        </motion.div>

        {reducedMotion === false && (
          <div className="mt-7 flex justify-center">
            <Button
              type="button"
              variant="outline"
              size="sm"
              aria-label={paused ? "Play testimonials" : "Pause testimonials"}
              onClick={() => setPaused((current) => !current)}
              className="border-[#eadbc9] bg-white text-[#29231d] hover:bg-[#fff7ec]"
            >
              {paused ? (
                <Play aria-hidden="true" />
              ) : (
                <Pause aria-hidden="true" />
              )}
              {paused ? "Play stories" : "Pause stories"}
            </Button>
          </div>
        )}

        <div
          className="mt-7 grid h-[34rem] grid-cols-1 gap-5 overflow-hidden [mask-image:linear-gradient(to_bottom,transparent,black_10%,black_90%,transparent)] sm:h-[38rem] md:grid-cols-2 lg:h-[42rem] lg:grid-cols-3"
          role="region"
          aria-label="Y-VIA testimonials"
        >
          <TestimonialColumn
            testimonials={columns[0]}
            duration={38}
            active={inView && !paused}
          />
          <TestimonialColumn
            testimonials={columns[1]}
            duration={43}
            active={inView && !paused}
            decorative
            className="hidden md:block"
          />
          <TestimonialColumn
            testimonials={columns[2]}
            duration={41}
            active={inView && !paused}
            decorative
            className="hidden lg:block"
          />
        </div>
      </div>
    </section>
  )
}
