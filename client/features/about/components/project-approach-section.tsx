const information = [
  "Youth organizations / institutions and their core programmes",
  "Volunteer profiles, interests, skills and aspirations",
  "Programmes, activities and training available to young people",
  "Partners, supporters and collaboration across the network",
  "Participation stories, monitoring tools and local outcomes",
] as const

const process = [
  "The national coordinator manages the system with stakeholders, district coordinators, centre managers and volunteers.",
  "Each district has a focal person who connects local participation to the national system.",
  "Volunteers record time contributed to community activities through their account.",
  "Local coordinators verify contributions before national reporting and recognition.",
] as const

export function ProjectApproachSection() {
  return (
    <section
      aria-labelledby="project-approach-title"
      className="bg-white px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="max-w-3xl">
          <p className="text-xs font-semibold tracking-[0.18em] text-primary-text uppercase">
            Volunteer information and recognition
          </p>
          <h2
            id="project-approach-title"
            className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl"
          >
            A clearer record of youth participation.
          </h2>
          <p className="mt-5 text-sm leading-7 text-[#625950] sm:text-base sm:leading-8">
            VMIS provides a consistent way to record volunteer participation,
            connect coordinators and recognize contributions across communities.
          </p>
        </div>

        <div className="mt-10 grid gap-10 lg:grid-cols-2 lg:gap-16">
          <div>
            <h3 className="text-xl font-semibold">
              Information brought together
            </h3>
            <ul className="mt-5 space-y-3 text-sm leading-7 text-[#50473d]">
              {information.map((item) => (
                <li key={item} className="flex gap-3">
                  <span aria-hidden="true" className="text-primary-text">
                    •
                  </span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h3 className="text-xl font-semibold">
              How participation is recorded
            </h3>
            <ol className="mt-5 space-y-4">
              {process.map((item, index) => (
                <li key={item} className="grid grid-cols-[2rem_1fr] gap-3">
                  <span className="grid size-8 place-items-center rounded-full bg-[#fff1df] text-xs font-semibold text-primary-text">
                    {index + 1}
                  </span>
                  <p className="pt-1 text-sm leading-7 text-[#50473d]">
                    {item}
                  </p>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>
    </section>
  )
}
