"use client"

import { useState } from "react"
import Image from "next/image"

import { authImages } from "@/lib/site-images"
import { cn } from "@/lib/utils"
import styles from "./auth-card-layout.module.css"

const slides = [
  {
    src: authImages.hands,
    alt: "Volunteers raising their hands during a Y-VIA session",
    caption: "Be the change.",
    position: "30% center",
  },
  {
    src: authImages.wool,
    alt: "Volunteers in traditional dress spinning wool together",
    caption: "Lead with purpose.",
    position: "40% center",
  },
  {
    src: authImages.saplings,
    alt: "Young volunteers holding saplings they are about to plant",
    caption: "Serve with heart.",
    position: "45% center",
  },
  {
    src: authImages.yviaLeadership,
    alt: "Y-VIA volunteers in green vests posing and laughing together",
    caption:
      "Build practical leadership skills while driving civic engagement.",
    position: "30% center",
  },
] as const

const INTERVAL_MS = 6000

export function AuthImageSlider() {
  const [index, setIndex] = useState(0)
  const [paused, setPaused] = useState(false)

  const showNext = () => setIndex((current) => (current + 1) % slides.length)

  return (
    <div
      className="relative h-full min-h-0 overflow-hidden rounded-2xl bg-muted"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      {slides.map((slide, position) => (
        <Image
          key={slide.src}
          src={slide.src}
          alt={position === index ? slide.alt : ""}
          aria-hidden={position !== index}
          fill
          sizes="(min-width: 64rem) calc(50vw - 2rem), 1px"
          fetchPriority={position === 0 ? "high" : "low"}
          className={cn(
            "object-cover transition-[opacity,transform] duration-[700ms,8000ms] ease-linear motion-reduce:scale-100 motion-reduce:transition-none",
            position === index ? "scale-105 opacity-100" : "scale-100 opacity-0"
          )}
          style={{ objectPosition: slide.position }}
        />
      ))}
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-linear-to-t from-black/80 via-black/10 to-black/25"
      />

      <div className="absolute inset-x-0 bottom-0 flex flex-col items-center gap-6 p-8 text-center text-white">
        <div className="flex flex-col items-center gap-3">
          <p className="text-sm font-medium text-white/80">
            Young Volunteers In Action (Y-VIA)
          </p>
          <p
            aria-live={paused ? "polite" : "off"}
            className="[font-family:var(--font-public-heading),Georgia,serif] text-3xl font-medium tracking-tight text-balance lg:text-4xl"
          >
            {slides[index].caption}
          </p>
        </div>
        <div role="group" aria-label="Choose a slide" className="flex gap-2">
          {slides.map((slide, position) => (
            <button
              key={slide.src}
              type="button"
              aria-label={`Show slide ${position + 1}: ${slide.caption}`}
              aria-current={position === index}
              onClick={() => setIndex(position)}
              className="flex h-4 items-center focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
            >
              <span
                className={cn(
                  "relative block h-1 overflow-hidden rounded-full bg-white/40 transition-[width] duration-300 motion-reduce:transition-none",
                  position === index ? "w-12" : "w-6"
                )}
              >
                {position === index ? (
                  <span
                    key={`${index}-${slide.src}`}
                    onAnimationEnd={showNext}
                    className={cn(
                      "absolute inset-0 rounded-full bg-white",
                      styles.progress,
                      paused && "[animation-play-state:paused]"
                    )}
                    style={
                      {
                        "--duration": `${INTERVAL_MS}ms`,
                      } as React.CSSProperties
                    }
                  />
                ) : null}
              </span>
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
