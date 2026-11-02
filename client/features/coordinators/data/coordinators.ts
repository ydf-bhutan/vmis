import type { StaticImageData } from "next/image"

import lekiImage from "@/assets/coordinators/leki-wangmo-rai.webp"
import khendenImage from "@/assets/home-page/voice-khenden.webp"
import wangchenImage from "@/assets/home-page/voice-wangchen.webp"

export type Coordinator = {
  id: string
  name: string
  role: "Dzongkhag Coordinator" | "Organization / Institution Coordinator"
  dzongkhag: string
  organization: string | null
  location: string
  quote: string
  image: StaticImageData
}

// Profiles and quotes are supplied in the coordinator page design.
export const coordinators: readonly Coordinator[] = [
  {
    id: "leki-wangmo-rai",
    name: "Leki Wangmo Rai",
    role: "Dzongkhag Coordinator",
    dzongkhag: "Thimphu",
    organization: null,
    location: "Thimphu",
    quote:
      "My role is to help young people see where they can contribute and support them in taking that first step.",
    image: lekiImage,
  },
  {
    id: "wangchen-thinley",
    name: "Wangchen Thinley",
    role: "Organization / Institution Coordinator",
    dzongkhag: "Thimphu",
    organization: "YHSS Thimphu",
    location: "YHSS Thimphu",
    quote:
      "Volunteering gives young people the chance to put their skills into practice while learning to care for others.",
    image: wangchenImage,
  },
  {
    id: "khenden-zangmo",
    name: "Khenden Zangmo",
    role: "Dzongkhag Coordinator",
    dzongkhag: "Thimphu",
    organization: null,
    location: "Thimphu",
    quote:
      "I want every volunteer to feel welcomed, supported, and confident that their contribution matters.",
    image: khendenImage,
  },
]
