"use client"

import { motion } from "framer-motion"
import type { StaticImageData } from "next/image"

import { useReducedMotionPreference } from "@/hooks/use-reduced-motion-preference"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent } from "@/components/ui/card"
import { cn } from "@/lib/utils"

type TestimonialItem = {
  quote: string
  name: string
  role: string
  location?: string
  image?: StaticImageData
}

type TestimonialColumnProps = {
  testimonials: readonly TestimonialItem[]
  duration: number
  active: boolean
  decorative?: boolean
  className?: string
}

export function TestimonialColumn({
  testimonials,
  duration,
  active,
  decorative = false,
  className,
}: TestimonialColumnProps) {
  const reducedMotion = useReducedMotionPreference()
  const scrolling = reducedMotion === false

  return (
    <div
      aria-hidden={decorative || undefined}
      className={cn(
        "min-w-0 px-2",
        scrolling && "testimonial-v2-column overflow-hidden",
        className
      )}
    >
      <div
        className={scrolling ? "testimonial-v2-track" : undefined}
        style={
          scrolling
            ? {
                animationDuration: `${duration}s`,
                animationPlayState: active ? undefined : "paused",
              }
            : undefined
        }
      >
        {(scrolling ? [false, true] : [false]).map((duplicate) => (
          <ul
            key={String(duplicate)}
            aria-hidden={duplicate || undefined}
            className={cn(
              "gap-5 pb-5",
              scrolling
                ? "flex flex-col"
                : "grid md:grid-cols-2 lg:grid-cols-3",
              duplicate && "testimonial-v2-duplicate"
            )}
          >
            {testimonials.map((testimonial, index) => (
              <motion.li
                key={`${testimonial.name}-${index}`}
                tabIndex={decorative || duplicate ? -1 : 0}
                whileHover={reducedMotion ? undefined : { y: -6 }}
                whileFocus={reducedMotion ? undefined : { y: -6 }}
                transition={{ duration: 0.2 }}
                className="rounded-2xl outline-none focus-visible:ring-2 focus-visible:ring-primary-text focus-visible:ring-offset-2"
              >
                <Card className="gap-0 rounded-2xl border border-[#eadbc9] bg-white py-0 text-[#29231d] ring-0">
                  <CardContent className="px-6 pt-7 pb-6">
                    <blockquote>
                      <div className="mb-5 flex items-start justify-between gap-4">
                        <Badge
                          variant="outline"
                          className="border-[#eadbc9] bg-[#fff7ec] text-[#9a3412]"
                        >
                          {testimonial.role}
                        </Badge>
                        <span
                          aria-hidden="true"
                          className="font-serif text-5xl leading-none text-[#c2410c]"
                        >
                          “
                        </span>
                      </div>
                      <p className="text-sm leading-7 font-medium break-words whitespace-pre-wrap text-[#40362d] sm:text-base">
                        {testimonial.quote}
                      </p>
                      <footer className="mt-6 flex items-center gap-3 border-t border-[#eadbc9] pt-5">
                        <Avatar
                          size="lg"
                          className="size-11 ring-1 ring-[#eadbc9]"
                        >
                          {testimonial.image && (
                            <AvatarImage src={testimonial.image.src} alt="" />
                          )}
                          <AvatarFallback>
                            {testimonial.name.slice(0, 1)}
                          </AvatarFallback>
                        </Avatar>
                        <div className="min-w-0">
                          <cite className="block font-semibold break-words not-italic">
                            {testimonial.name}
                          </cite>
                          {testimonial.location && (
                            <span className="block text-xs leading-5 text-[#625950]">
                              {testimonial.location}
                            </span>
                          )}
                        </div>
                      </footer>
                    </blockquote>
                  </CardContent>
                </Card>
              </motion.li>
            ))}
          </ul>
        ))}
      </div>
    </div>
  )
}
