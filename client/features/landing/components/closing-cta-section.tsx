import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { Button } from "@/components/ui/button"

export function ClosingCtaSection() {
  return (
    <section
      id="take-part"
      aria-labelledby="take-part-title"
      className="bg-[#fffdfa] px-4 py-20 text-center text-[#29231d] sm:px-6 sm:py-24 lg:px-8 lg:py-28"
    >
      <div className="mx-auto max-w-2xl">
        <h2
          id="take-part-title"
          className="text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
        >
          Your community has a place for your contribution.
        </h2>
        <p className="mt-5 text-sm leading-7 text-[#625950] sm:mt-6 sm:text-base sm:leading-8">
          Join Young Volunteers in Action and grow through service, teamwork and
          leadership. Bring your ideas, your energy and your willingness to
          help.
        </p>
        <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row sm:flex-wrap">
          <Button
            nativeButton={false}
            render={<Link href="/register" />}
            size="lg"
            className="h-11 w-full rounded-xl px-5 sm:w-auto"
          >
            Join as Volunteer <ArrowUpRight aria-hidden="true" />
          </Button>
          <Button
            nativeButton={false}
            render={<Link href="/join" />}
            variant="outline"
            size="lg"
            className="h-11 w-full rounded-xl border-[#e7ddd2] bg-white px-5 text-[#29231d] hover:bg-[#fff7ec] sm:w-auto"
          >
            Apply as Coordinator
          </Button>
        </div>
      </div>
    </section>
  )
}
