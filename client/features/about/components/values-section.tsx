const values = [
  {
    number: "01",
    title: "Volunteerism with integrity",
    description:
      "Serve honestly, take responsibility for commitments and act with care for the people and communities you support.",
  },
  {
    number: "02",
    title: "Inclusivity",
    description:
      "Welcome different perspectives and encourage equal participation so every young person can contribute.",
  },
  {
    number: "03",
    title: "Youth leadership & participation",
    description:
      "Give young people space to share ideas, take initiative and lead projects with guidance that supports growth.",
  },
  {
    number: "04",
    title: "Maintain Respectful and safe Spaces for all",
    description:
      "Maintain respectful and safe spaces for all youth. Respect peers and the community, and support participation with care.",
  },
] as const

export function ValuesSection() {
  return (
    <section
      id="our-values"
      aria-labelledby="our-values-title"
      className="scroll-mt-28 bg-[#fff7ec] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="mx-auto max-w-3xl text-center">
          <p className="text-sm font-medium text-primary-text">Our values</p>
          <h2
            id="our-values-title"
            className="mt-4 text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            How we show up matters.
          </h2>
          <p className="mx-auto mt-4 max-w-2xl text-sm leading-7 text-[#625950] sm:text-base">
            Our values guide how we serve, work together and support one
            another.
          </p>
        </div>

        <ol className="mt-10 grid gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-4">
          {values.map((value) => (
            <li
              key={value.number}
              className="border-t border-primary-text pt-5"
            >
              <span className="text-xs font-semibold text-primary-text">
                {value.number}
              </span>
              <h3 className="mt-3 text-xl font-semibold">{value.title}</h3>
              <p className="mt-3 text-sm leading-7 text-[#625950]">
                {value.description}
              </p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
