import type { StaticImageData } from "next/image"

import { coordinators } from "@/features/coordinators/data/coordinators"
import khendenImage from "@/assets/home-page/voice-khenden.webp"
import peldenImage from "@/assets/home-page/voice-pelden.webp"
import wangchenImage from "@/assets/home-page/voice-wangchen.webp"

export type Testimonial = {
  quote: string
  name: string
  role: string
  location: string
  image: StaticImageData
}

export const featuredVoices: readonly Testimonial[] = [
  {
    quote:
      "I joined because I wanted to help. What I found was a place to share my ideas, learn from others and become more confident in what I could contribute.",
    role: "Y-VIA Volunteer",
    name: "Pelden Wangchuk",
    location: "YHSS, Thimphu",
    image: peldenImage,
  },
  {
    quote:
      "The most rewarding part is seeing young people take ownership of an idea. My role is to encourage them, help them plan and give them space to lead.",
    role: "Organization / Institution Coordinator",
    name: "Wangchen Thinley",
    location: "YHSS, Thimphu",
    image: wangchenImage,
  },
  {
    quote:
      "Every organisation brings a different experience. Helping coordinators share those experiences gives us a chance to learn from one another and support our volunteers better.",
    role: "Dzongkhag Coordinator",
    name: "Khenden Zangmo",
    location: "Thimphu",
    image: khendenImage,
  },
]

export const scrollingTestimonials: readonly Testimonial[] = [
  ...coordinators.map(({ quote, name, role, location, image }) => ({
    quote,
    name,
    role,
    location,
    image,
  })),
  ...featuredVoices,
]
