"use client"

import { useRef, useState } from "react"
import { motion, useInView } from "framer-motion"
import { Pause, Play } from "lucide-react"

import { useReducedMotionPreference } from "@/hooks/use-reduced-motion-preference"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { TestimonialColumn } from "@/components/ui/testimonial-v2"
import { Skeleton } from "@/components/ui/skeleton"
import { usePublicTestimonials } from "@/features/testimonials/hooks/use-testimonials"

export function ScrollingTestimonialsSection() {
  const sectionRef = useRef<HTMLElement>(null)
  const inView = useInView(sectionRef, { margin: "0px 0px -10% 0px" })
  const reducedMotion = useReducedMotionPreference()
  const [paused, setPaused] = useState(false)
  const query = usePublicTestimonials()
  const testimonials = query.data?.data ?? []
  const columns = [0, 2, 4].map((offset) => [
    ...testimonials.slice(offset % (testimonials.length || 1)),
    ...testimonials.slice(0, offset % (testimonials.length || 1)),
  ])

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
          <Badge variant="outline" className="bg-white">
            Voices of Y-VIA
          </Badge>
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

        {testimonials.length > 0 && reducedMotion === false && (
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

        {query.isPending ? (
          <div role="status" aria-label="Loading testimonials" className="mt-7">
            <Skeleton className="h-64 w-full" />
          </div>
        ) : query.isError ? (
          <div role="alert" className="mt-7 text-center">
            <p>Testimonials could not be loaded.</p>
            <Button
              variant="outline"
              className="mt-3"
              onClick={() => void query.refetch()}
            >
              Retry testimonials
            </Button>
          </div>
        ) : testimonials.length === 0 ? (
          <p className="mt-7 text-center text-sm text-muted-foreground">
            Volunteer stories will appear here once published.
          </p>
        ) : (
          <div
            className={
              reducedMotion === false
                ? "mt-7 grid h-[34rem] grid-cols-1 gap-5 overflow-hidden [mask-image:linear-gradient(to_bottom,transparent,black_10%,black_90%,transparent)] sm:h-[38rem] md:grid-cols-2 lg:h-[42rem] lg:grid-cols-3"
                : "mt-7"
            }
            role="region"
            aria-label="Y-VIA testimonials"
          >
            {reducedMotion !== false ? (
              <TestimonialColumn
                testimonials={testimonials}
                duration={38}
                active={false}
              />
            ) : (
              <>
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
              </>
            )}
          </div>
        )}
      </div>
    </section>
  )
}
