import type { StaticImageData } from "next/image"

/**
 * Registry of the site's static photography, served from `public/images/`.
 * Each entry pairs the public URL with the intrinsic size `next/image` needs,
 * so components pass `siteImages.<group>.<name>` straight to `src`.
 */
function image(src: string, width: number, height: number): StaticImageData {
  return { src: `/images/${src}`, width, height }
}

export const siteImages = {
  brand: {
    ydfEmblem: image("brand/ydf-emblem.png", 461, 492),
  },
  hero: {
    volunteersGroup: image("hero/volunteers-group.webp", 2048, 1380),
    volunteersInSession: image("hero/volunteers-in-session.webp", 2048, 1365),
    climateAction: image("hero/climate-action.webp", 2048, 1365),
    youthParticipation: image("hero/youth-participation.webp", 2048, 1365),
  },
  programmes: {
    nurtureATree: image("programmes/nurture-a-tree.webp", 1400, 800),
    walkTheTalk: image("programmes/walk-the-talk.webp", 2048, 1152),
    upshift: image("programmes/upshift.webp", 2048, 1536),
  },
  about: {
    volunteerSpeaking: image("about/volunteer-speaking.webp", 1200, 1500),
    treePlanting: image("about/tree-planting.webp", 3024, 4032),
  },
  people: {
    queenMother: image("people/queen-mother.webp", 1800, 1200),
    vicePresident: image("people/vice-president.webp", 1440, 1440),
  },
  backgrounds: {
    pageHeroTopography: image(
      "backgrounds/page-hero-topography.webp",
      1920,
      1080
    ),
    eventBannerHills: image("backgrounds/event-banner-hills.webp", 1920, 1080),
  },
} as const

export const authImages = {
  hands: "/images/auth/hands.jpg",
  wool: "/images/auth/wool.jpg",
  saplings: "/images/auth/saplings.jpg",
  yviaLeadership: "/images/auth/yvia-leadership.jpg",
} as const
