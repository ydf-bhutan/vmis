import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { Button } from "@/components/ui/button"

export function AboutClosingCta() {
  return (
    <section
      aria-labelledby="about-cta-title"
      className="bg-primary-button px-4 py-16 text-center text-white sm:px-6 sm:py-20 lg:px-8"
    >
      <div className="mx-auto max-w-3xl">
        <p className="text-xs font-semibold tracking-[0.2em] text-white/75 uppercase">
          Young Volunteers In Action
        </p>
        <h2
          id="about-cta-title"
          className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
        >
          Be the change. Lead with purpose. Serve with heart.
        </h2>
        <p className="mx-auto mt-5 max-w-2xl text-sm leading-7 text-white/85 sm:text-base">
          Bring your ideas, your energy and your willingness to help. Find your
          place in a network that grows through service.
        </p>
        <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
          <Button
            nativeButton={false}
            render={<Link href="/register/volunteer" />}
            className="w-full bg-white text-[#8f2f0c] hover:bg-[#fff7ec] sm:w-auto"
          >
            Join Y-VIA <ArrowUpRight aria-hidden="true" />
          </Button>
          <Button
            nativeButton={false}
            render={<Link href="/register/cluster-coordinator" />}
            variant="outline"
            className="w-full border-white/45 bg-transparent text-white hover:bg-white/10 hover:text-white sm:w-auto"
          >
            Apply as Coordinator
          </Button>
        </div>
      </div>
    </section>
  )
}
