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
import heroTwoImage from "@/assets/hero-banner/climate-action-tree-planting.webp"
import heroThreeImage from "@/assets/hero-banner/vmis-hero-3.webp"
import heroFourImage from "@/assets/hero-banner/youth-participation-laya.webp"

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
    alt: "Volunteers' hands place a young sapling in the soil",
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
      "Y-VIA members work together in hands-on group activities, sharing skills and learning from one another through active participation.",
    image: heroFourImage,
    alt: "Y-VIA members in green vests work together at an outdoor activity table",
  },
] as const

const AUTOPLAY_DELAY = 6500

const TRANSITION_DURATION = 850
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
  const transitionLockRef = useRef(false)
  const [isPaused, setIsPaused] = useState(false)
  const [isDocumentVisible, setIsDocumentVisible] = useState(true)
  const [imageFlight, setImageFlight] = useState<ImageFlight | null>(null)
  const [firstImageLoaded, setFirstImageLoaded] = useState(false)
  const previewPositionsRef = useRef(
    new Map<number, Pick<DOMRect, "left" | "top">>()
  )
  const nextButtonRef = useRef<HTMLButtonElement>(null)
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
            const { left, top, width } = card.getBoundingClientRect()
            if (!width) return

            const cardIndex = Number(card.dataset.slideIndex)
            positions.set(cardIndex, { left, top })
          })
        previewPositionsRef.current = positions
      }

      const hero = sectionRef.current
      if (preview && hero && shouldAnimate) {
        const bounds = hero.getBoundingClientRect()
        const source = preview.getBoundingClientRect()
        const image = slides[index].image

        if (
          source.width > 0 &&
          source.height > 0 &&
          getComputedStyle(preview).visibility === "visible"
        ) {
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

      // The active preview leaves the strip. Keep keyboard focus in the controls.
      if (preview === document.activeElement) {
        nextButtonRef.current?.focus({ preventScroll: true })
      }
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

    const track = sectionRef.current?.querySelector(".hero-flow-track")
    if (!track) return

    const gap = Number.parseFloat(getComputedStyle(track).columnGap) || 0
    const animations: Animation[] = []
    track
      .querySelectorAll<HTMLButtonElement>("[data-slide-index]")
      .forEach((card) => {
        const { left, top, width } = card.getBoundingClientRect()
        if (!width) return

        const cardIndex = Number(card.dataset.slideIndex)
        const previous = previousPositions.get(cardIndex)
        const deltaX = previous ? previous.left - left : width + gap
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

    const timer = window.setTimeout(() => {
      if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        showNext()
      }
    }, AUTOPLAY_DELAY)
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
        className="hero-section relative isolate overflow-clip bg-stone-950 text-white"
        onFocusCapture={(event) => {
          if (
            event.target.matches(":focus-visible") &&
            !event.target.closest(".hero-rotation")
          ) {
            setIsPaused(true)
          }
        }}
        onKeyDown={(event) => {
          if (event.repeat || event.altKey || event.ctrlKey || event.metaKey)
            return
          if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
            event.preventDefault()
            if (event.key === "ArrowLeft") showPrevious()
            else showNext()
          }
        }}
      >
        <div className="absolute inset-0" aria-hidden="true">
          {slides.map((item, index) =>
            index === 0 ||
            index === activeSlide ||
            index === backgroundSlide ||
            firstImageLoaded ? (
              <Image
                key={item.image.src}
                src={item.image}
                alt=""
                fill
                preload={index === 0}
                loading={index === 0 ? undefined : "eager"}
                fetchPriority={index === 0 ? undefined : "low"}
                onLoad={
                  index === 0 ? () => setFirstImageLoaded(true) : undefined
                }
                onError={
                  index === 0 ? () => setFirstImageLoaded(true) : undefined
                }
                sizes="100vw"
                className={cn(
                  "object-cover object-center",
                  index === backgroundSlide ? "opacity-100" : "opacity-0"
                )}
              />
            ) : null
          )}
        </div>

        <div className="hero-shade absolute inset-0 z-[2]" aria-hidden="true" />

        <div className="relative z-10 px-4 sm:px-8">
          <div className="hero-layout mx-auto w-full max-w-7xl">
            <div className="hero-copy min-w-0">
              <div
                role="group"
                aria-roledescription="slide"
                aria-label={`${activeSlide + 1} of ${slides.length}`}
                aria-live={isPaused ? "polite" : "off"}
              >
                <p className="hero-copy-kicker mb-3 text-sm font-semibold text-orange-100">
                  {slide.eyebrow}
                </p>
                <h1 className="hero-copy-title font-semibold">
                  {slide.title.join(" ")}
                </h1>
                <p className="hero-copy-description mt-4 max-w-[52ch] text-sm leading-relaxed text-white sm:text-base">
                  {slide.description}
                </p>
              </div>
              <Button
                size="lg"
                nativeButton={false}
                role="link"
                render={<Link href="#upcoming-events" />}
                className="mt-5 min-h-11 bg-primary-button px-5 text-base text-primary-button-foreground hover:bg-primary-button-hover"
              >
                Explore opportunities
                <ArrowUpRight data-icon="inline-end" />
              </Button>
            </div>

            <div className="hero-controls flex w-fit items-center gap-1 self-end rounded-xl bg-[#29231d]/95 p-1 sm:gap-2">
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Previous slide"
                onClick={showPrevious}
                className="size-11 text-white hover:bg-white/20 hover:text-white"
              >
                <ArrowLeft aria-hidden="true" />
              </Button>
              <Button
                ref={nextButtonRef}
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Next slide"
                onClick={showNext}
                className="size-11 text-white hover:bg-white/20 hover:text-white"
              >
                <ArrowRight aria-hidden="true" />
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={isPaused ? "Play slideshow" : "Pause slideshow"}
                onClick={() => setIsPaused((paused) => !paused)}
                className="hero-rotation size-11 text-white hover:bg-white/20 hover:text-white"
              >
                {isPaused ? (
                  <Play aria-hidden="true" />
                ) : (
                  <Pause aria-hidden="true" />
                )}
              </Button>
              <span
                className="pr-2 text-xs font-medium text-white tabular-nums lg:hidden"
                aria-hidden="true"
              >
                {activeSlide + 1}/{slides.length}
              </span>
              <nav
                aria-label="Choose a featured slide"
                className="hidden gap-1 border-l border-white/35 pl-3 lg:flex"
              >
                {slides.map((item, index) => (
                  <Button
                    key={item.image.src}
                    type="button"
                    variant="ghost"
                    aria-label={`Show slide ${index + 1}: ${item.eyebrow}`}
                    aria-pressed={index === activeSlide}
                    onClick={() => selectSlide(index)}
                    className={cn(
                      "size-8 rounded-md p-0 text-xs text-white tabular-nums hover:bg-white/20 hover:text-white",
                      index === activeSlide &&
                        "bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover hover:text-primary-button-foreground"
                    )}
                  >
                    {index + 1}
                  </Button>
                ))}
              </nav>
            </div>

            <nav
              aria-label="Slide previews"
              className="hero-flow-track flex items-end justify-end gap-3"
            >
              {orderedSlides.map((item) => (
                <Button
                  key={item.image.src}
                  type="button"
                  variant="ghost"
                  aria-label={`Show slide ${item.index + 1}: ${item.eyebrow}`}
                  data-slide-index={item.index}
                  onClick={(event) =>
                    selectSlide(item.index, event.currentTarget)
                  }
                  className="hero-flow-card relative overflow-hidden rounded-lg border border-white/40 p-0 text-left hover:border-white focus-visible:ring-white"
                >
                  <Image
                    src={item.image}
                    alt=""
                    fill
                    sizes="(min-width: 100rem) 14rem, (min-width: 58rem) 14vw, (min-width: 48rem) 8rem, 7rem"
                    className="hero-flow-card-image object-cover"
                  />
                  <span
                    aria-hidden="true"
                    className="absolute inset-x-0 bottom-0 hidden bg-[#29231d]/95 px-3 py-2 text-sm font-medium whitespace-normal text-white sm:block"
                  >
                    {item.cardTitle}
                  </span>
                </Button>
              ))}
            </nav>
          </div>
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
