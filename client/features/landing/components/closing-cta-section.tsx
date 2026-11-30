import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { Button } from "@/components/ui/button"

export function ClosingCtaSection() {
  return (
    <section
      id="take-part"
      aria-labelledby="take-part-title"
      className="bg-[#fffdfa] px-4 py-16 text-center text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto max-w-2xl">
        <h2
          id="take-part-title"
          className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
        >
          Your community has a place for your contribution.
        </h2>
        <p className="mt-4 text-sm leading-7 text-[#625950] sm:text-base">
          Join Young Volunteers In Action and grow through service, teamwork and
          leadership. Bring your ideas, your energy and your willingness to
          help.
        </p>
        <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row sm:flex-wrap">
          <Button
            nativeButton={false}
            render={<Link href="/register" />}

            className="w-full px-5 sm:w-auto"
          >
            Sign up <ArrowUpRight aria-hidden="true" />
          </Button>
        </div>
      </div>
    </section>
  )
}
