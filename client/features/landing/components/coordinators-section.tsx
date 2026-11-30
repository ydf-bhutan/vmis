import Link from "next/link"
import { ArrowRight } from "lucide-react"

import { Button } from "@/components/ui/button"

export function CoordinatorsSection() {
  return (
    <section
      id="directory"
      aria-labelledby="home-coordinators-title"
      className="bg-[#fffdfa] px-4 py-12 text-[#29231d] sm:px-6 sm:py-16 lg:px-8"
    >
      <div className="mx-auto max-w-2xl text-center">
        <h2
          id="home-coordinators-title"
          className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
        >
          Meet the people behind the action
        </h2>
        <p className="mt-4 text-sm leading-7 text-[#50473d] sm:text-base">
          Our coordinators connect volunteers with local activities, encourage
          participation, and support their communities across Bhutan.
        </p>
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/coordinators#directory" />}
          className="mt-8"
        >
          View coordinator directory <ArrowRight aria-hidden="true" />
        </Button>
      </div>
    </section>
  )
}
