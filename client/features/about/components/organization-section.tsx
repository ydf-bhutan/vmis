import Image from "next/image"
import { ArrowUpRight } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { siteImages } from "@/lib/site-images"

const relationships = [
  {
    name: "YDF",
    description:
      "The parent organisation supporting youth development in Bhutan.",
  },
  {
    name: "Y-VIA",
    description:
      "The youth network bringing volunteerism, leadership and civic engagement into practice.",
  },
  {
    name: "VMIS",
    description:
      "The digital platform supporting volunteer registration, verified service and programme information.",
  },
] as const

export function OrganizationSection() {
  return (
    <section
      id="ydf-and-yvia"
      aria-labelledby="organization-title"
      className="scroll-mt-28 bg-white px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto grid w-full max-w-7xl items-center gap-10 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)] lg:gap-16">
        <div>
          <div className="flex items-center gap-4">
            <Image
              src={siteImages.brand.ydfEmblem}
              alt="Bhutan Youth Development Fund emblem"
              width={96}
              height={102}
              sizes="72px"
              className="h-auto w-16 sm:w-20"
            />
            <div>
              <p className="text-sm font-medium text-primary-text">
                The organisation behind the network
              </p>
              <p className="mt-1 text-sm text-[#625950]">
                Parent Organization / Institution
              </p>
            </div>
          </div>
          <h2
            id="organization-title"
            className="mt-6 text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Youth development connected to community action.
          </h2>
          <div className="mt-5 max-w-2xl space-y-4 text-sm leading-7 text-[#50473d] sm:text-base sm:leading-8">
            <p>
              The Bhutan Youth Development Fund supports young people through
              education, skills development, leadership and community
              engagement. Y-VIA is part of this commitment, creating
              opportunities to serve and participate in community life.
            </p>
            <p>
              YDF&apos;s Programmes &amp; Skills Development Department supports
              Y-VIA&apos;s work alongside volunteers, coordinators and partner
              organisations.
            </p>
          </div>
          <Button
            nativeButton={false}
            render={
              <a
                href="https://www.bhutanyouth.org/"
                target="_blank"
                rel="noopener noreferrer"
              />
            }
            className="mt-7 rounded-xl"
          >
            Learn more about YDF <ArrowUpRight aria-hidden="true" />
          </Button>
        </div>

        <div className="grid gap-4">
          {relationships.map((item) => (
            <Card
              key={item.name}
              className="rounded-2xl border border-[#eadbc9] bg-[#fffdfa] shadow-none ring-0"
            >
              <CardContent className="grid gap-2 p-5 sm:grid-cols-[5rem_1fr] sm:items-start sm:p-6">
                <h3 className="text-xl font-semibold text-primary-text">
                  {item.name}
                </h3>
                <p className="text-sm leading-7 text-[#625950]">
                  {item.description}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  )
}
