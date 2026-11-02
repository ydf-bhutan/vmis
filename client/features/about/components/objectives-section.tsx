import { Card, CardContent } from "@/components/ui/card"

const items = [
  {
    title: "Support youth and communities",
    description:
      "Identify programmes supporting youth and communities, leveraging youth perspectives to guide YDF’s development initiatives.",
  },
  {
    title: "Build partnerships",
    description:
      "Involve dynamic partnerships and actively participate in community-based programmes led by YDF and partner agencies.",
  },
  {
    title: "Develop leadership",
    description:
      "Mobilise Y-VIA members across national and international agencies through targeted leadership programmes.",
  },
  {
    title: "Connect the network",
    description:
      "Establish and consolidate a countrywide youth network to strengthen regional and global connectivity.",
  },
] as const

export function ObjectivesSection() {
  return (
    <section
      aria-labelledby="objectives-section-title"
      className="bg-white px-4 py-12 text-[#29231d] sm:px-6 sm:py-16 lg:px-8"
    >
      <div className="mx-auto w-full max-w-7xl">
        <p className="text-xs font-semibold tracking-[0.18em] text-primary-text uppercase">
          What we aim to do
        </p>
        <h2
          id="objectives-section-title"
          className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl"
        >
          Our objectives
        </h2>
        <div className="mt-8 grid gap-5 md:grid-cols-2">
          {items.map((item) => (
            <Card
              key={item.title}
              className="min-w-0 rounded-2xl border border-[#eadbc9] bg-[#fffdfa] shadow-none ring-0"
            >
              <CardContent className="p-6 sm:p-8">
                <h3 className="text-xl font-semibold">{item.title}</h3>
                <p className="mt-3 text-sm leading-7 text-[#625950]">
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
