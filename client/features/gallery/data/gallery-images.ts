import type { StaticImageData } from "next/image"

import communityImage from "@/assets/hero-banner/vmis-hero-1.webp"
import plantingTogetherImage from "@/assets/hero-banner/vmis-hero-2.webp"
import learningSessionImage from "@/assets/hero-banner/vmis-hero-3.webp"
import ydfCommunityImage from "@/assets/hero-banner/vmis-hero-4.webp"
import hillsideServiceImage from "@/assets/home-page/about-community.webp"
import youngPlantersImage from "@/assets/home-page/about-tree-planting.webp"
import nurtureTreeImage from "@/assets/home-page/programme-nurture-a-tree.webp"
import upshiftImage from "@/assets/home-page/programme-upshift.webp"
import wellbeingTeamImage from "@/assets/home-page/programme-walk-the-talk.webp"
import khendenImage from "@/assets/home-page/voice-khenden.webp"
import peldenImage from "@/assets/home-page/voice-pelden.webp"
import wangchenImage from "@/assets/home-page/voice-wangchen.webp"

export type GalleryImage = {
  id: string
  src: StaticImageData
  title: string
  category: string
  alt: string
  aspect: string
  position?: string
  eventDetails: {
    date: string
    venue: string
    participants: string
    isSample: boolean
  }
  story?: string
}

// Illustrative details supplied for the gallery preview; these photos are not
// verified as records of the same event.
const sampleEventDetails = {
  date: "1 October 2026",
  venue: "Bhutan Youth Development Fund (YDF), Thimphu",
  participants: "Youth participants from GCIT",
  isSample: true,
} as const

export const galleryImages: readonly GalleryImage[] = [
  {
    id: "community-ready-to-serve",
    src: communityImage,
    title: "A community ready to serve",
    category: "Community",
    alt: "A large group of Y-VIA volunteers gathered outdoors in Bhutan",
    aspect: "aspect-[4/3]",
    eventDetails: sampleEventDetails,
  },
  {
    id: "young-planters",
    src: youngPlantersImage,
    title: "Small steps, lasting roots",
    category: "Environment",
    alt: "Two young volunteers beside a newly planted sapling",
    aspect: "aspect-[4/5]",
    eventDetails: sampleEventDetails,
  },
  {
    id: "learning-together",
    src: learningSessionImage,
    title: "Learning together",
    category: "Youth learning",
    alt: "Young volunteers taking part in an indoor learning session",
    aspect: "aspect-[4/3]",
    eventDetails: sampleEventDetails,
  },
  {
    id: "upshift-conversation",
    src: upshiftImage,
    title: "Confidence in every voice",
    category: "Leadership",
    alt: "Three young volunteers speaking together during a group activity",
    aspect: "aspect-[4/5]",
    eventDetails: sampleEventDetails,
    position: "object-[48%_center]",
    story:
      "UPSHIFT helps young people develop creative solutions through social innovation and entrepreneurship.",
  },
  {
    id: "planting-together",
    src: plantingTogetherImage,
    title: "Planting for tomorrow",
    category: "Environment",
    alt: "Volunteers working together to plant a sapling",
    aspect: "aspect-[4/3]",
    eventDetails: sampleEventDetails,
  },
  {
    id: "digital-skills",
    src: khendenImage,
    title: "Digital skills in action",
    category: "Innovation",
    alt: "A young participant presenting beside a computer workstation",
    aspect: "aspect-[4/5]",
    eventDetails: sampleEventDetails,
    position: "object-center",
  },
  {
    id: "ydf-community",
    src: ydfCommunityImage,
    title: "Many hands, one community",
    category: "Community",
    alt: "Y-VIA volunteers gathered on the steps of the Bhutan Youth Development Fund",
    aspect: "aspect-[4/3]",
    eventDetails: sampleEventDetails,
  },
  {
    id: "hillside-service",
    src: hillsideServiceImage,
    title: "Care for our shared spaces",
    category: "Service",
    alt: "A Y-VIA volunteer working on a green hillside",
    aspect: "aspect-[4/5]",
    eventDetails: sampleEventDetails,
    position: "object-[40%_center]",
  },
  {
    id: "ready-to-respond",
    src: peldenImage,
    title: "Ready to respond",
    category: "Service",
    alt: "A young volunteer wearing a Bhutan Red Cross vest",
    aspect: "aspect-[4/5]",
    eventDetails: sampleEventDetails,
  },
  {
    id: "nurturing-the-land",
    src: nurtureTreeImage,
    title: "Steady work, lasting change",
    category: "Environment",
    alt: "Young volunteers caring for plants on a hillside",
    aspect: "aspect-[4/3]",
    eventDetails: sampleEventDetails,
    story:
      "Nurture A Tree supports youth-led tree planting and environmental stewardship.",
  },
  {
    id: "young-leader",
    src: wangchenImage,
    title: "Young people leading",
    category: "Leadership",
    alt: "A young participant at an indoor youth event",
    aspect: "aspect-[4/5]",
    eventDetails: sampleEventDetails,
  },
  {
    id: "wellbeing-team",
    src: wellbeingTeamImage,
    title: "Showing up for wellbeing",
    category: "Wellbeing",
    alt: "A volunteer wellbeing team standing together outdoors",
    aspect: "aspect-[4/3]",
    eventDetails: sampleEventDetails,
    story:
      "Walk the Talk encourages healthier lifestyles through peer education and community outreach.",
  },
] as const
