import { Compass, HeartHandshake } from "lucide-react"

import { Card, CardContent } from "@/components/ui/card"

export function PurposeSection() {
  return (
    <section
      id="our-purpose"
      aria-labelledby="our-purpose-title"
      className="scroll-mt-28 bg-white px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="mx-auto max-w-4xl text-center">
          <p className="text-sm font-medium text-primary-text">Our purpose</p>
          <h2
            id="our-purpose-title"
            className="mt-4 max-w-4xl text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Guided by Gross National Happiness.
            <br />
            Put into practice through service.
          </h2>
          <p className="mx-auto mt-4 max-w-2xl text-sm leading-7 text-[#625950] sm:text-base">
            Our vision and mission guide the network’s work with young people
            and communities.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-2">
          <Card className="rounded-2xl border border-[#eadbc9] bg-[#fffdfa] shadow-none ring-0">
            <CardContent className="p-6 sm:p-8">
              <Compass
                aria-hidden="true"
                className="size-8 text-primary-text"
              />
              <p className="mt-6 text-sm font-medium text-primary-text">
                Our vision
              </p>
              <h3 className="mt-3 text-2xl font-semibold">
                Youth leadership for a happier Bhutan.
              </h3>
              <p className="mt-4 text-sm leading-7 text-[#50473d] sm:text-base">
                To be recognized as the leading youth network in Bhutan
                dedicated towards achieving Gross National Happiness (GNH)
                through volunteerism and leadership.
              </p>
            </CardContent>
          </Card>
          <Card className="rounded-2xl border border-[#eadbc9] bg-[#fff7ec] shadow-none ring-0">
            <CardContent className="p-6 sm:p-8">
              <HeartHandshake
                aria-hidden="true"
                className="size-8 text-primary-text"
              />
              <p className="mt-6 text-sm font-medium text-primary-text">
                Our mission
              </p>
              <h3 className="mt-3 text-2xl font-semibold">
                Working together for people, culture and the environment.
              </h3>
              <p className="mt-4 text-sm leading-7 text-[#50473d] sm:text-base">
                Through advocacy, active participation, capacity building and
                volunteerism, Y-VIA addresses issues concerning communities,
                people, culture and the environment in partnership with relevant
                agencies, and builds a dynamic, strong and sustainable youth
                network.
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
    </section>
  )
}
