const information = [
  "Youth Organizations / Institutions, including existing and new groups, and formal and informal Organizations / Institutions.",
  "The mandates and core programmes of youth Organizations / Institutions.",
  "Volunteer profiles, including name, age, grade, contact details, school, district, skills, ambitions and aspirations.",
  "Programmes and activities available to young people, supporting programme mapping.",
  "The skills and knowledge of people working with youth.",
  "Training offered to young people by youth Organizations / Institutions.",
  "Partners and supporters of youth Organizations / Institutions, supporting stakeholder analysis.",
  "Monitoring tools used by youth Organizations / Institutions.",
  "Stories of youth participation in community building.",
  "Documentation of youth stories.",
  "Challenges and opportunities.",
  "Collaboration and networking among youth Organizations / Institutions.",
] as const

const process = [
  "The national coordinator manages the data management system, working closely with national stakeholders, district focal persons or coordinators, centre managers and young volunteers.",
  "Each district has a focal person with a unique code linked to the main system.",
  "District focal persons or coordinators provide young people with a unique code when they register as volunteers.",
  "Volunteers use their unique codes to record the time they contribute when initiating community service or volunteering in their communities.",
  "Volunteers notify their focal persons of their community work. After validating the information, focal persons approve the records in the system and notify the national coordinator.",
  "The national coordinator reviews the records, prepares information and shares it with the relevant organisations each month.",
  "YDF oversees the data management system, including stakeholder correspondence, information collection, monitoring and analysis of project outcomes, report preparation and liaison with external professionals as needed.",
  "YDF produces a newsletter twice a year and shares updates on youth and volunteerism through social media with support from the core team.",
] as const

export function ProjectApproachSection() {
  return (
    <section
      aria-labelledby="project-approach-title"
      className="bg-white px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="mx-auto max-w-4xl text-center">
          <p className="text-sm font-medium text-primary-text">
            Volunteer information and recognition
          </p>
          <h2
            id="project-approach-title"
            className="mt-4 max-w-4xl text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Project approach and volunteer management
          </h2>
          <p className="mx-auto mt-4 max-w-2xl text-sm leading-7 text-[#625950] sm:text-base">
            Learn about the proposed approach to recording and recognizing
            volunteer contributions.
          </p>
        </div>
        <div className="mt-10 grid items-start gap-6 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
          <div className="min-w-0 rounded-2xl border border-[#eadbc9] bg-[#fff7ec] p-6 sm:p-8">
            <h3 className="text-2xl font-semibold">
              Project approach and strategy
            </h3>
            <p className="mt-4 text-sm leading-7 text-[#50473d]">
              YDF envisages a reliable online database to support the
              information shared with researchers, partners and policymakers.
              The database brings together information about volunteers, youth
              Organizations / Institutions and their work, helping build a
              clearer picture of youth participation beyond assumptions. The
              information includes:
            </p>
            <ul className="mt-6 list-disc space-y-3 pl-5 text-sm leading-7 text-[#50473d]">
              {information.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
          <div className="min-w-0 rounded-2xl border border-[#eadbc9] bg-[#fffdfa] p-6 sm:p-8">
            <h3 className="text-2xl font-semibold">
              Managing volunteers and recording data
            </h3>
            <p className="mt-4 text-sm leading-7 text-[#50473d]">
              The proposed data management approach systematically records young
              volunteers&apos; contributions to their communities and supports
              recognition of their service. It sets out the following process
              for coordination among stakeholders and volunteers:
            </p>
            <ol className="mt-6 space-y-5">
              {process.map((item, index) => (
                <li
                  key={item}
                  className="grid grid-cols-[2rem_minmax(0,1fr)] items-start gap-3"
                >
                  <span className="grid size-8 place-items-center rounded-full bg-[#fff1df] text-xs font-semibold text-primary-text">
                    {index + 1}
                  </span>
                  <p className="pt-0.5 text-sm leading-7 text-[#50473d]">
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
