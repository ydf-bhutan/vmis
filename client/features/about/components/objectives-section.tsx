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
      className="bg-white px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="mx-auto max-w-3xl text-center">
          <p className="text-sm font-medium text-primary-text">
            What we aim to do
          </p>
          <h2
            id="objectives-section-title"
            className="mt-4 text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Our objectives
          </h2>
          <p className="mx-auto mt-4 max-w-2xl text-sm leading-7 text-[#625950] sm:text-base">
            Our objectives guide how Y-VIA supports young people and their
            communities.
          </p>
        </div>
        <div className="mt-10 grid gap-x-10 md:grid-cols-2">
          {items.map((item) => (
            <article
              key={item.title}
              className="min-w-0 border-t border-[#eadbc9] py-5"
            >
              <h3 className="text-xl font-semibold">{item.title}</h3>
              <p className="mt-3 text-sm leading-7 text-[#625950]">
                {item.description}
              </p>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
