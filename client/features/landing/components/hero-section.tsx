"use client"

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react"
import Image from "next/image"
import Link from "next/link"
import { ArrowLeft, ArrowRight, ArrowUpRight, Pause, Play } from "lucide-react"

import { Header } from "@/components/header"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import heroOneImage from "@/assets/hero-banner/vmis-hero-1.webp"
import heroTwoImage from "@/assets/hero-banner/vmis-hero-2.webp"
import heroThreeImage from "@/assets/hero-banner/vmis-hero-3.webp"
import heroFourImage from "@/assets/hero-banner/vmis-hero-4.webp"

const slides = [
  {
    eyebrow: "Volunteerism with integrity",
    cardTitle: "Shared purpose",
    title: ["Serve with purpose.", "Grow together."],
    description:
      "Y-VIA brings young people together for community service, civic responsibility and meaningful participation.",
    image: heroOneImage,
    alt: "Y-VIA volunteers gathered outdoors in Bhutan",
  },
  {
    eyebrow: "Nurture a Tree",
    cardTitle: "Climate action",
    title: ["Plant for today.", "Protect tomorrow."],
    description:
      "Tree-planting initiatives empower young people to lead climate action and strengthen environmental stewardship in their communities.",
    image: heroTwoImage,
    alt: "Y-VIA volunteers planting a sapling together",
  },
  {
    eyebrow: "Capacity building",
    cardTitle: "Essential skills",
    title: ["Build the skills", "to lead and act."],
    description:
      "Y-VIA activities develop communication, creative problem-solving, self-management, teamwork and leadership.",
    image: heroThreeImage,
    alt: "Young Y-VIA volunteers taking part in an indoor activity",
  },
  {
    eyebrow: "A countrywide youth network",
    cardTitle: "Youth participation",
    title: ["Connected across Bhutan.", "United through service."],
    description:
      "Across schools, institutions and communities, Y-VIA connects young people through participation, volunteerism and shared responsibility.",
    image: heroFourImage,
    alt: "A large group of Y-VIA volunteers outside the Youth Development Fund",
  },
] as const

const AUTOPLAY_DELAY = 6500

const TRANSITION_DURATION = 1300
const TRANSITION_EASING = "cubic-bezier(0.4, 0, 0.2, 1)"

type ImageFlight = {
  id: number
  index: number
  image: (typeof slides)[number]["image"]
  clip: string
  startTransform: string
  endTransform: string
  imageWidth: number
  imageHeight: number
}

export function HeroSection() {
  const sectionRef = useRef<HTMLElement>(null)
  const [activeSlide, setActiveSlide] = useState(0)
  const [backgroundSlide, setBackgroundSlide] = useState(0)
  const [hasTransitioned, setHasTransitioned] = useState(false)
  const transitionLockRef = useRef(false)
  const [isPaused, setIsPaused] = useState(false)
  const [isDocumentVisible, setIsDocumentVisible] = useState(true)
  const [imageFlight, setImageFlight] = useState<ImageFlight | null>(null)
  const previewPositionsRef = useRef(
    new Map<number, Pick<DOMRect, "left" | "top">>()
  )
  const imageFlightRef = useRef<HTMLDivElement>(null)
  const imageFlightIdRef = useRef(0)

  const selectSlide = useCallback(
    (index: number, origin?: HTMLButtonElement) => {
      if (index === activeSlide || transitionLockRef.current) return

      const preview =
        origin ??
        sectionRef.current?.querySelector<HTMLButtonElement>(
          `[data-slide-index="${index}"]`
        )

      const shouldAnimate = !window.matchMedia(
        "(prefers-reduced-motion: reduce)"
      ).matches

      if (shouldAnimate) {
        const positions = new Map<number, Pick<DOMRect, "left" | "top">>()
        sectionRef.current
          ?.querySelectorAll<HTMLButtonElement>("[data-slide-index]")
          .forEach((card) => {
            const cardIndex = Number(card.dataset.slideIndex)
            const { left, top } = card.getBoundingClientRect()
            positions.set(cardIndex, { left, top })
          })
        previewPositionsRef.current = positions
      }

      const hero = sectionRef.current
      if (preview && hero && shouldAnimate) {
        const bounds = hero.getBoundingClientRect()
        const source = preview.getBoundingClientRect()
        const image = slides[index].image

        if (source.width > 0 && source.height > 0) {
          const left = source.left - bounds.left
          const top = source.top - bounds.top
          const fullScale = Math.max(
            bounds.width / image.width,
            bounds.height / image.height
          )
          const cardScale = Math.max(
            source.width / image.width,
            source.height / image.height
          )
          const imageWidth = image.width * fullScale
          const imageHeight = image.height * fullScale
          const startX = left + (source.width - image.width * cardScale) / 2
          const startY = top + (source.height - image.height * cardScale) / 2
          const endX = (bounds.width - imageWidth) / 2
          const endY = (bounds.height - imageHeight) / 2
          const radius = getComputedStyle(preview).borderTopLeftRadius

          transitionLockRef.current = true
          imageFlightIdRef.current += 1
          setImageFlight({
            id: imageFlightIdRef.current,
            index,
            image,
            clip: `inset(${top}px ${bounds.width - left - source.width}px ${bounds.height - top - source.height}px ${left}px round ${radius})`,
            startTransform: `translate3d(${startX}px, ${startY}px, 0) scale(${cardScale / fullScale})`,
            endTransform: `translate3d(${endX}px, ${endY}px, 0) scale(1)`,
            imageWidth,
            imageHeight,
          })
        } else {
          setBackgroundSlide(index)
        }
      } else {
        setBackgroundSlide(index)
      }

      setHasTransitioned(true)
      setActiveSlide(index)
    },
    [activeSlide]
  )

  const showNext = useCallback(() => {
    selectSlide((activeSlide + 1) % slides.length)
  }, [activeSlide, selectSlide])

  const showPrevious = useCallback(() => {
    selectSlide((activeSlide - 1 + slides.length) % slides.length)
  }, [activeSlide, selectSlide])

  useLayoutEffect(() => {
    const previousPositions = previewPositionsRef.current
    if (previousPositions.size === 0) return

    const animations: Animation[] = []
    sectionRef.current
      ?.querySelectorAll<HTMLButtonElement>("[data-slide-index]")
      .forEach((card) => {
        const cardIndex = Number(card.dataset.slideIndex)
        const previous = previousPositions.get(cardIndex)
        const { left, top } = card.getBoundingClientRect()
        const deltaX = previous ? previous.left - left : card.offsetWidth + 16
        const deltaY = previous ? previous.top - top : 0
        if (Math.abs(deltaX) < 1 && Math.abs(deltaY) < 1) return

        const animation = card.animate(
          [
            { translate: `${deltaX}px ${deltaY}px`, opacity: previous ? 1 : 0 },
            { translate: "0px 0px", opacity: 1 },
          ],
          {
            duration: TRANSITION_DURATION,
            easing: TRANSITION_EASING,
          }
        )
        animation.onfinish = () => animation.cancel()
        animations.push(animation)
      })

    previewPositionsRef.current.clear()

    return () => animations.forEach((animation) => animation.cancel())
  }, [activeSlide])

  useEffect(() => {
    const handleVisibilityChange = () => setIsDocumentVisible(!document.hidden)
    document.addEventListener("visibilitychange", handleVisibilityChange)
    return () =>
      document.removeEventListener("visibilitychange", handleVisibilityChange)
  }, [])

  useEffect(() => {
    if (
      isPaused ||
      imageFlight ||
      !isDocumentVisible ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      return
    }

    const timer = window.setTimeout(showNext, AUTOPLAY_DELAY)
    return () => window.clearTimeout(timer)
  }, [activeSlide, imageFlight, isDocumentVisible, isPaused, showNext])

  useLayoutEffect(() => {
    const element = imageFlightRef.current
    const image = element?.querySelector("img")
    if (!element || !image || !imageFlight) return

    // Reveal a full-size canvas while moving the uncropped photo with a
    // uniform scale. This avoids layout on every frame and never stretches it.
    const options: KeyframeAnimationOptions = {
      duration: TRANSITION_DURATION,
      easing: TRANSITION_EASING,
      fill: "both",
    }
    const reveal = element.animate(
      [
        { clipPath: imageFlight.clip },
        { clipPath: "inset(0px 0px 0px 0px round 0px)" },
      ],
      options
    )
    const movement = image.animate(
      [
        { transform: imageFlight.startTransform },
        { transform: imageFlight.endTransform },
      ],
      options
    )

    const finish = () => {
      setBackgroundSlide(imageFlight.index)
      setImageFlight(null)
      transitionLockRef.current = false
    }
    reveal.onfinish = finish

    // A resize invalidates the captured geometry; finish at the responsive
    // background instead of leaving an incorrectly sized animation on screen.
    window.addEventListener("resize", finish, { once: true })
    return () => {
      window.removeEventListener("resize", finish)
      reveal.onfinish = null
      reveal.cancel()
      movement.cancel()
    }
  }, [imageFlight])

  const slide = slides[activeSlide]
  const orderedSlides = slides
    .map((_, offset) => {
      const index = (activeSlide + offset) % slides.length
      return { ...slides[index], index }
    })
    .slice(1)

  return (
    <>
      <Header showLoginCurrent={false} variant="hero" />
      <section
        id="top"
        ref={sectionRef}
        aria-label="Featured youth opportunities"
        aria-roledescription="carousel"
        className="hero-section relative isolate flex h-dvh min-h-0 flex-col overflow-hidden bg-stone-950 px-5 text-white sm:px-8"
        onKeyDown={(event) => {
          if (!event.repeat && event.key === "ArrowLeft") showPrevious()
          if (!event.repeat && event.key === "ArrowRight") showNext()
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
              loading={index === 0 ? undefined : "eager"}
              fetchPriority={index === 0 ? undefined : "low"}
              sizes="100vw"
              className={cn(
                "object-cover object-center",
                index === backgroundSlide ? "opacity-100" : "opacity-0"
              )}
            />
          ))}
        </div>

        <div
          className="hero-shade pointer-events-none absolute inset-0 z-[2] bg-linear-to-b from-black/50 via-black/30 via-45% to-transparent to-85% xl:bg-linear-to-r xl:from-black/52 xl:via-black/28 xl:via-45% xl:to-transparent xl:to-80%"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute inset-x-0 bottom-0 z-[2] h-52 bg-linear-to-t from-black/30 to-transparent"
          aria-hidden="true"
        />

        <div aria-hidden="true" className="h-20 shrink-0 sm:h-[84px]" />

        <div className="hero-content relative z-10 mx-auto flex min-h-0 w-full max-w-7xl flex-1 items-center pt-8 pb-[21rem] sm:pb-[23rem] lg:pt-0 xl:pb-0 xl:pl-24">
          <div
            key={activeSlide}
            role="group"
            aria-roledescription="slide"
            aria-label={`${activeSlide + 1} of ${slides.length}`}
            className="hero-copy max-w-[40rem]"
            data-transitioned={hasTransitioned}
          >
            <p className="hero-copy-kicker mb-4 text-xs font-semibold tracking-[0.22em] text-orange-100 uppercase sm:mb-5 sm:text-sm">
              {slide.eyebrow}
            </p>
            <h1 className="hero-copy-title text-[clamp(1.5rem,7vw,2.25rem)] leading-[1.02] font-semibold tracking-[-0.045em] sm:text-5xl lg:text-[3.5rem] xl:text-[3.75rem]">
              <span className="block">{slide.title[0]}</span>
              <span className="block">{slide.title[1]}</span>
            </h1>
            <p className="hero-copy-description mt-5 max-w-lg text-sm leading-6 text-white/85 sm:mt-6 sm:text-base sm:leading-7 xl:max-w-sm">
              {slide.description}
            </p>
            <Button
              size="lg"
              nativeButton={false}
              render={<Link href="#upcoming-events" />}
              className="hero-copy-cta mt-6 h-11 rounded-md bg-primary-button px-6 text-base text-primary-button-foreground shadow-lg shadow-black/20 hover:bg-primary-button-hover sm:mt-8"
            >
              Explore opportunities
              <ArrowUpRight data-icon="inline-end" />
            </Button>
          </div>
        </div>

        <nav
          aria-label="Choose a featured slide"
          className="absolute bottom-24 left-5 z-20 hidden -translate-y-1/2 xl:top-1/2 xl:bottom-auto xl:left-[max(2rem,calc((100%_-_80rem)/2_+_1.5rem))] xl:block"
        >
          <div className="relative flex flex-col gap-2 py-1">
            <span
              className="absolute top-3 bottom-3 left-[0.21875rem] w-px bg-white/30"
              aria-hidden="true"
            >
              <span
                className="absolute left-0 w-px bg-orange-300 transition-transform duration-700 ease-out"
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
                aria-label={`Show slide ${index + 1}: ${item.eyebrow}`}
                aria-pressed={index === activeSlide}
                onClick={() => selectSlide(index)}
                className="relative h-8 w-12 justify-start gap-2 rounded-full p-0 text-white hover:bg-white/10 hover:text-white"
              >
                <span
                  className={cn(
                    "relative z-10 size-2 rounded-full border border-white/45 bg-white/55 transition-[transform,background-color,border-color] duration-300",
                    index === activeSlide &&
                      "scale-125 border-orange-300 bg-orange-300"
                  )}
                />
                <span
                  className={cn(
                    "text-xs font-medium text-white/55 tabular-nums transition-colors duration-300",
                    index === activeSlide && "text-white"
                  )}
                >
                  {String(index + 1).padStart(2, "0")}
                </span>
              </Button>
            ))}
          </div>
        </nav>

        <nav
          aria-label="Slide previews"
          className="hero-flow-track absolute right-0 bottom-24 left-0 z-20 flex snap-x snap-mandatory [scrollbar-width:none] items-center gap-3 overflow-x-auto px-5 pb-1 sm:gap-4 sm:px-8 xl:top-auto xl:bottom-[8%] xl:left-[76%] xl:h-auto xl:translate-y-0 xl:gap-4 xl:overflow-visible xl:px-0 xl:pb-0 [&::-webkit-scrollbar]:hidden"
        >
          {orderedSlides.map((item) => (
            <Button
              key={item.image.src}
              type="button"
              variant="ghost"
              aria-label={`Show slide ${item.index + 1}: ${item.eyebrow}`}
              aria-pressed={item.index === activeSlide}
              data-slide-index={item.index}
              onClick={(event) => selectSlide(item.index, event.currentTarget)}
              className={cn(
                "hero-flow-card group relative h-36 w-28 shrink-0 snap-start overflow-hidden rounded-lg border border-white/15 p-0 text-left shadow-xl shadow-black/20 hover:border-white/45 sm:h-44 sm:w-36 xl:h-[20.5rem] xl:w-[17rem] xl:rounded-2xl"
              )}
            >
              <Image
                src={item.image}
                alt=""
                fill
                sizes="(max-width: 1279px) 208px, 272px"
                className="hero-flow-card-image object-cover"
              />
              <span className="absolute inset-0 bg-linear-to-t from-black/80 via-black/10 to-transparent" />
              <span className="absolute top-3 left-3 rounded-full border border-white/30 bg-black/20 px-2 py-1 text-[10px] font-medium tracking-[0.14em] text-white/90 backdrop-blur-sm sm:top-4 sm:left-4 sm:text-xs">
                {String(item.index + 1).padStart(2, "0")}
              </span>
              <span className="absolute right-3 bottom-3 left-3 text-left sm:right-4 sm:bottom-4 sm:left-4">
                <span className="block truncate text-sm font-semibold text-white sm:text-base">
                  {item.cardTitle}
                </span>
                <span className="mt-1 block text-xs text-white/70 sm:text-sm">
                  Bhutan · Y-VIA
                </span>
              </span>
            </Button>
          ))}
        </nav>

        <div className="hero-controls absolute right-0 bottom-5 left-0 z-20 flex items-center justify-center gap-2 sm:bottom-7 xl:right-auto xl:bottom-[7%] xl:left-[46%] xl:justify-start">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Previous slide"
            onClick={showPrevious}
            className="size-11 rounded-full bg-white/75 text-stone-900 shadow-lg shadow-black/15 backdrop-blur-sm transition-transform duration-300 hover:scale-105 hover:bg-white"
          >
            <ArrowLeft aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Next slide"
            onClick={showNext}
            className="size-11 rounded-full bg-white/75 text-stone-900 shadow-lg shadow-black/15 backdrop-blur-sm transition-transform duration-300 hover:scale-105 hover:bg-white"
          >
            <ArrowRight aria-hidden="true" />
          </Button>
          <span className="ml-2 text-xs font-medium tracking-[0.14em] text-white/85 tabular-nums sm:text-sm">
            {String(activeSlide + 1).padStart(2, "0")} / {slides.length}
          </span>
          <div className="ml-3 hidden h-1 w-36 overflow-hidden rounded-full bg-white/25 sm:block lg:w-48">
            <div
              key={`${activeSlide}-${isPaused}-${Boolean(imageFlight)}-${isDocumentVisible}`}
              className={cn(
                "h-full origin-left rounded-full bg-orange-300",
                !isPaused &&
                  !imageFlight &&
                  isDocumentVisible &&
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
            className="ml-1 size-11 rounded-full bg-black/25 text-white backdrop-blur-sm hover:bg-black/40 hover:text-white"
          >
            {isPaused ? (
              <Play aria-hidden="true" />
            ) : (
              <Pause aria-hidden="true" />
            )}
          </Button>
        </div>

        {imageFlight && (
          <div
            key={imageFlight.id}
            ref={imageFlightRef}
            aria-hidden="true"
            className="hero-image-flight"
            style={{ clipPath: imageFlight.clip }}
          >
            <Image
              src={imageFlight.image}
              alt=""
              sizes="100vw"
              loading="eager"
              className="absolute top-0 left-0 max-w-none origin-top-left"
              style={{
                width: imageFlight.imageWidth,
                height: imageFlight.imageHeight,
                transform: imageFlight.startTransform,
              }}
            />
          </div>
        )}
      </section>
    </>
  )
}
