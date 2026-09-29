"use client"

import { useCallback, useEffect, useState } from "react"
import Image from "next/image"
import Link from "next/link"
import { ArrowLeft, ArrowRight, ArrowUpRight, Pause, Play } from "lucide-react"

import { LoginHeader } from "@/components/login-header"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import fieldVolunteersImage from "@/assets/hero-banner/df16e350-48db-4669-a792-f8baed241d11.jpeg"
import communityVolunteersImage from "@/assets/hero-banner/ea8df914-2753-4b21-913c-8139ea331e0e (2).jpeg"
import volunteersWithGyalyumImage from "@/assets/hero-banner/With Gyalyum.jpg"
import groupVolunteersImage from "@/assets/hero-banner/DSC02597.jpeg"

const slides = [
  {
    eyebrow: "Volunteer. Lead. Grow.",
    title: "Turn your time into lasting impact.",
    description:
      "Discover Y-VIA opportunities across Bhutan, serve your community, and build a verified record of every contribution.",
    image: fieldVolunteersImage,
    alt: "Y-VIA volunteers working together outdoors",
  },
  {
    eyebrow: "Opportunities across Bhutan",
    title: "Find a cause. Show up. Make it count.",
    description:
      "Browse activities, register in a few steps, and use simple digital check-ins to keep your service history accurate.",
    image: communityVolunteersImage,
    alt: "Y-VIA volunteers gathered at an outdoor community activity",
  },
  {
    eyebrow: "Build your volunteer journey",
    title: "Your service tells a story worth sharing.",
    description:
      "Bring your verified hours, skills, leadership, certificates, and milestones together in one digital portfolio.",
    image: volunteersWithGyalyumImage,
    alt: "Y-VIA volunteers posing together in Bhutan",
  },
  {
    eyebrow: "Make an impact together",
    title: "Be part of something bigger than yourself.",
    description:
      "Join fellow volunteers in meaningful activities and see the difference your shared effort makes in your community.",
    image: groupVolunteersImage,
    alt: "A large group of Y-VIA volunteers posing together",
  },
] as const

const AUTOPLAY_DELAY = 6500

export function HeroSection() {
  const [activeSlide, setActiveSlide] = useState(0)
  const [isPaused, setIsPaused] = useState(false)
  const [isHovering, setIsHovering] = useState(false)
  const [isDocumentVisible, setIsDocumentVisible] = useState(true)

  const showNext = useCallback(() => {
    setActiveSlide((current) => (current + 1) % slides.length)
  }, [])

  const showPrevious = useCallback(() => {
    setActiveSlide((current) => (current - 1 + slides.length) % slides.length)
  }, [])

  useEffect(() => {
    const handleVisibilityChange = () => setIsDocumentVisible(!document.hidden)
    document.addEventListener("visibilitychange", handleVisibilityChange)
    return () =>
      document.removeEventListener("visibilitychange", handleVisibilityChange)
  }, [])

  useEffect(() => {
    if (
      isPaused ||
      isHovering ||
      !isDocumentVisible ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      return
    }

    const timer = window.setTimeout(showNext, AUTOPLAY_DELAY)
    return () => window.clearTimeout(timer)
  }, [activeSlide, isDocumentVisible, isHovering, isPaused, showNext])

  const slide = slides[activeSlide]
  const orderedSlides = slides.map((_, offset) => {
    const index = (activeSlide + offset) % slides.length
    return { ...slides[index], index }
  })

  return (
    <section
      id="top"
      aria-label="Featured youth opportunities"
      aria-roledescription="carousel"
      className="relative isolate flex min-h-svh flex-col overflow-hidden bg-stone-950 text-white"
      onMouseEnter={() => setIsHovering(true)}
      onMouseLeave={() => setIsHovering(false)}
      onKeyDown={(event) => {
        if (event.key === "ArrowLeft") showPrevious()
        if (event.key === "ArrowRight") showNext()
      }}
    >
      <div className="absolute inset-0" aria-hidden="true">
        {slides.map((item, index) => (
          <Image
            key={item.image.src}
            src={item.image}
            alt=""
            fill
            preload={index === 0}
            loading={index === 0 ? undefined : "lazy"}
            sizes="100vw"
            className={cn(
              "object-cover object-center transition-[opacity,transform] duration-1000 ease-out motion-reduce:transition-none",
              index === activeSlide
                ? "hero-image-active opacity-100"
                : "pointer-events-none scale-[1.03] opacity-0"
            )}
          />
        ))}
      </div>

      <div
        className="pointer-events-none absolute inset-0 bg-black/35"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute inset-0 bg-linear-to-r from-black/65 via-black/30 to-black/15"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute inset-0 bg-linear-to-t from-black/55 via-transparent to-black/20"
        aria-hidden="true"
      />

      <LoginHeader showLoginCurrent={false} />

      <div className="relative z-10 mx-auto flex w-full max-w-[1600px] flex-1 items-center px-5 pt-10 pb-[23rem] sm:px-8 sm:pb-[25rem] lg:pt-0 lg:pb-0 lg:pl-[18.5%]">
        <div
          key={activeSlide}
          role="group"
          aria-roledescription="slide"
          aria-label={`${activeSlide + 1} of ${slides.length}`}
          className="hero-copy max-w-xl"
        >
          <p className="hero-copy-kicker mb-4 text-xs font-semibold tracking-[0.22em] text-orange-100 uppercase sm:mb-5 sm:text-sm">
            {slide.eyebrow}
          </p>
          <h1 className="hero-copy-title max-w-[12ch] text-4xl leading-[0.98] font-semibold tracking-[-0.055em] text-balance sm:text-6xl lg:text-[4.5rem]">
            {slide.title}
          </h1>
          <p className="hero-copy-description mt-5 max-w-lg text-sm leading-6 text-white/85 sm:mt-6 sm:text-base sm:leading-7">
            {slide.description}
          </p>
          <Button
            size="lg"
            nativeButton={false}
            render={<Link href="/resources" />}
            className="mt-6 h-11 rounded-md bg-primary-button px-6 text-base text-primary-button-foreground shadow-lg shadow-black/20 hover:bg-primary-button-hover sm:mt-8"
          >
            Explore opportunities
            <ArrowUpRight data-icon="inline-end" />
          </Button>
        </div>
      </div>

      <nav
        aria-label="Choose a featured slide"
        className="absolute bottom-24 left-5 z-20 hidden flex-col items-center gap-3 lg:flex"
      >
        <span className="mb-1 text-xs font-semibold text-white tabular-nums">
          {String(activeSlide + 1).padStart(2, "0")}
        </span>
        <span className="relative h-36 w-px bg-white/30" aria-hidden="true">
          <span
            className="absolute top-0 left-0 w-px bg-white transition-transform duration-500"
            style={{
              height: `${100 / slides.length}%`,
              transform: `translateY(${activeSlide * 100}%)`,
            }}
          />
        </span>
        {slides.map((item, index) => (
          <Button
            key={item.image.src}
            type="button"
            variant="ghost"
            size="icon"
            aria-label={`Show slide ${index + 1}: ${item.eyebrow}`}
            aria-pressed={index === activeSlide}
            onClick={() => setActiveSlide(index)}
            className={cn(
              "absolute left-1/2 size-5 -translate-x-1/2 rounded-full p-0 text-[10px] text-transparent hover:bg-white/20",
              index === activeSlide && "bg-white text-stone-900 hover:bg-white"
            )}
            style={{ top: `${38 + index * 36}px` }}
          >
            {index + 1}
          </Button>
        ))}
        <span className="mt-1 text-xs text-white/60 tabular-nums">
          {String(slides.length).padStart(2, "0")}
        </span>
      </nav>

      <div className="absolute right-0 bottom-5 left-0 z-20 sm:bottom-7 lg:bottom-1/2 lg:translate-y-1/2">
        <div className="flex flex-col gap-3 lg:ml-[50.5%] lg:gap-4">
          <nav
            aria-label="Slide previews"
            className="flex snap-x snap-mandatory [scrollbar-width:none] items-center gap-3 overflow-x-auto px-5 pb-1 sm:gap-4 sm:px-8 lg:overflow-visible lg:px-0 lg:pr-0 [&::-webkit-scrollbar]:hidden"
          >
            {orderedSlides.map((item, position) => {
              const isActive = position === 0
              return (
                <Button
                  key={item.image.src}
                  type="button"
                  variant="ghost"
                  aria-label={`Show slide ${item.index + 1}: ${item.eyebrow}`}
                  aria-pressed={item.index === activeSlide}
                  onClick={() => setActiveSlide(item.index)}
                  className={cn(
                    "group relative h-36 w-28 shrink-0 snap-start overflow-hidden rounded-lg border border-white/15 p-0 text-left shadow-xl shadow-black/20 transition-[height,width,opacity] duration-500 hover:border-white/60 sm:h-44 sm:w-36 lg:h-[21.5rem] lg:w-[16.7rem] lg:rounded-xl",
                    isActive &&
                      "h-44 w-36 sm:h-52 sm:w-44 lg:h-[27.5rem] lg:w-[16.7rem]",
                    !isActive && "opacity-85 hover:opacity-100"
                  )}
                >
                  <Image
                    src={item.image}
                    alt=""
                    fill
                    sizes="(max-width: 640px) 144px, (max-width: 1024px) 176px, 267px"
                    className="object-cover transition-transform duration-700 group-hover:scale-105 motion-reduce:transition-none"
                  />
                  <span className="absolute inset-0 bg-linear-to-t from-black/75 via-black/5 to-transparent" />
                  <span className="absolute right-3 bottom-3 left-3 text-left sm:right-4 sm:bottom-4 sm:left-4">
                    <span className="block truncate text-sm font-semibold text-white sm:text-base">
                      {item.eyebrow}
                    </span>
                    <span className="mt-1 block text-xs text-white/70 sm:text-sm">
                      Bhutan
                    </span>
                  </span>
                </Button>
              )
            })}
          </nav>

          <div className="flex items-center gap-2 px-5 sm:px-8 lg:px-0">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label="Previous slide"
              onClick={showPrevious}
              className="size-10 rounded-full bg-white/75 text-stone-900 backdrop-blur-sm hover:bg-white"
            >
              <ArrowLeft aria-hidden="true" />
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label="Next slide"
              onClick={showNext}
              className="size-10 rounded-full bg-white/75 text-stone-900 backdrop-blur-sm hover:bg-white"
            >
              <ArrowRight aria-hidden="true" />
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label={isPaused ? "Play slideshow" : "Pause slideshow"}
              aria-pressed={isPaused}
              onClick={() => setIsPaused((paused) => !paused)}
              className="ml-auto size-10 rounded-full bg-black/25 text-white backdrop-blur-sm hover:bg-black/40 hover:text-white lg:hidden"
            >
              {isPaused ? (
                <Play aria-hidden="true" />
              ) : (
                <Pause aria-hidden="true" />
              )}
            </Button>
            <div className="ml-auto hidden h-1 w-36 overflow-hidden rounded-full bg-white/25 sm:block lg:ml-3 lg:w-48">
              <div
                key={`${activeSlide}-${isPaused}-${isHovering}`}
                className={cn(
                  "h-full origin-left rounded-full bg-white",
                  !isPaused &&
                    !isHovering &&
                    "motion-safe:animate-[hero-progress_6.5s_linear_forwards]"
                )}
              />
            </div>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label={isPaused ? "Play slideshow" : "Pause slideshow"}
              aria-pressed={isPaused}
              onClick={() => setIsPaused((paused) => !paused)}
              className="hidden size-10 rounded-full bg-black/25 text-white backdrop-blur-sm hover:bg-black/40 hover:text-white lg:inline-flex"
            >
              {isPaused ? (
                <Play aria-hidden="true" />
              ) : (
                <Pause aria-hidden="true" />
              )}
            </Button>
          </div>
        </div>
      </div>
    </section>
  )
}
