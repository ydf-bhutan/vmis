import type { ReactNode } from "react"
import Image from "next/image"

import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { siteImages } from "@/lib/site-images"

type InnerPageHeroProps = {
  id: string
  eyebrow: string
  title: string
  accent: string
  description: string
  children?: ReactNode
  className?: string
}

export function InnerPageHero({
  id,
  eyebrow,
  title,
  accent,
  description,
  children,
  className,
}: InnerPageHeroProps) {
  return (
    <section
      aria-labelledby={id}
      className={cn(
        "relative isolate -mt-20 overflow-hidden bg-[#fff7ec] px-4 pt-40 pb-16 text-[#29231d] sm:px-6 sm:pt-44 sm:pb-20 lg:px-8",
        className
      )}
    >
      <Image
        src={siteImages.backgrounds.pageHeroTopography}
        alt=""
        aria-hidden="true"
        fill
        sizes="100vw"
        className="pointer-events-none -z-10 object-cover opacity-20"
      />
      <div className="mx-auto w-full max-w-7xl">
        <Badge
          variant="outline"
          className="mb-7 h-auto border-[#eadbc9] bg-white/75 px-3 py-1 uppercase"
        >
          {eyebrow}
        </Badge>
        <h1
          id={id}
          className="max-w-4xl text-4xl font-semibold tracking-tight sm:text-5xl lg:text-[3.5rem]"
        >
          {title}
          <br />
          <span className="text-primary-text">{accent}</span>
        </h1>
        <p className="mt-5 max-w-2xl text-base leading-7 text-[#50473d] sm:text-lg sm:leading-8">
          {description}
        </p>
        {children}
      </div>
    </section>
  )
}
