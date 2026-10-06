import Image from "next/image"

import groupImage from "@/assets/hero-banner/vmis-hero-4.webp"
import { InnerPageHero } from "@/components/inner-page-hero"

export function AboutHero() {
  return (
    <InnerPageHero
      id="about-page-title"
      eyebrow="About Young Volunteers In Action"
      title="Young people. A shared purpose."
      accent="A contribution that matters."
      description="Y-VIA is a youth network under the Bhutan Youth Development Fund, bringing young people together through volunteerism, leadership and civic engagement."
    >
      <div className="relative mt-10 aspect-[4/3] w-full overflow-hidden rounded-2xl border border-white/70 shadow-xl shadow-[#8d5b37]/10 sm:aspect-[16/8] sm:rounded-3xl lg:aspect-[16/6]">
        <Image
          src={groupImage}
          alt="Y-VIA volunteers gathered at the Bhutan Youth Development Fund"
          fill
          preload
          sizes="(max-width: 640px) 100vw, 1280px"
          className="object-cover object-center"
        />
      </div>
    </InnerPageHero>
  )
}
