import { Footer } from "@/components/footer"
import Image from "next/image"
import localFont from "next/font/local"
import { BhutanMap } from "@/features/dzongkhags/components/bhutan-map"
import { AboutYviaSection } from "@/features/landing/components/about-yvia-section"
import { ClosingCtaSection } from "@/features/landing/components/closing-cta-section"
import { CoordinatorsSection } from "@/features/landing/components/coordinators-section"
import { GetInvolvedSection } from "@/features/landing/components/get-involved-section"
import { HeroSection } from "@/features/landing/components/hero-section"
import { ProgrammesSection } from "@/features/landing/components/programmes-section"
import { ScrollingTestimonialsSection } from "@/features/landing/components/scrolling-testimonials-section"
import { UpcomingEventsSection } from "@/features/landing/components/upcoming-events-section"
import { YdfSection } from "@/features/landing/components/ydf-section"
import queenMotherPortrait from "@/assets/home-page/queen-mother-message.webp"
import vicePresidentPortrait from "@/assets/home-page/vice-president-message.webp"
import styles from "./page.module.css"

const lora = localFont({
  src: "../node_modules/@fontsource-variable/lora/files/lora-latin-wght-normal.woff2",
  weight: "400 700",
  variable: "--font-home-heading",
  display: "swap",
})

export default function Page() {
  return (
    <>
      <main className={`${lora.variable} ${styles.home}`}>
        <HeroSection />
        <section
          aria-labelledby="royal-guidance-title"
          className="bg-[#f5f1e9] px-4 pt-12 pb-16 text-[#29231d] sm:px-6 sm:pt-14 sm:pb-20 lg:px-8 lg:pt-20 lg:pb-24"
        >
          <div className="mx-auto mb-12 max-w-4xl text-center sm:mb-16">
            <p className="mb-4 text-sm font-medium text-[#b54a00] sm:text-base">
              Royal guidance
            </p>
            <h2
              id="royal-guidance-title"
              className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
            >
              Words that guide us
            </h2>
            <p className="mx-auto mt-4 max-w-[65ch] text-base leading-relaxed text-[#625950] sm:text-lg">
              Reflections on young people and their role in Bhutan&apos;s
              future.
            </p>
          </div>

          <div className="mx-auto grid w-full max-w-6xl items-start gap-10 lg:min-h-[calc(100svh-8rem)] lg:grid-cols-[minmax(280px,0.78fr)_minmax(0,1.5fr)] lg:gap-16">
            <figure className="mx-auto w-full max-w-md lg:sticky lg:top-28 lg:mx-0">
              <div className="relative aspect-[4/5] overflow-hidden rounded-xl">
                <Image
                  src={queenMotherPortrait}
                  alt="Her Majesty Queen Mother Ashi Tseyring Pem Wangchuck in a garden"
                  fill
                  sizes="(max-width: 1023px) 100vw, 38vw"
                  className="object-cover object-[center_35%]"
                />
              </div>
              <figcaption className="mt-3 text-sm leading-6 text-[#625950]">
                Her Majesty Queen Mother Ashi Tseyring Pem Wangchuck,
                <br />
                President of YDF
              </figcaption>
            </figure>

            <div className="space-y-5 text-base leading-8 text-[#50473d]">
              <p className="text-sm leading-6 font-medium text-[#765331]">
                A message from the President of YDF
              </p>
              <blockquote className="border-l-2 border-[#c18a50] pl-5 text-[#29231d] sm:pl-6">
                “The youth comprise more than half of our total population and
                thus form an important target group. Therefore, the way we
                handle the development of youth will have a crucial bearing on
                every development goal that this nation has set collectively.
                Bhutan&apos;s effort to harness its human resources base to step
                into the next millennium as worthy human beings and productive
                citizens of the world should be sustained in the face of
                financial constraints. The Youth Development Fund can ensure
                that this noble objective is met now and in the future.”
              </blockquote>
              <p>
                The Bhutan Youth Development Fund is committed to making every
                youth a leader. As Bhutan&apos;s leading youth organization, we
                are working to ensure that all youth have equal access to
                education, meaningful employment and opportunities to develop
                their potential and to address the growing needs of our youth.
                Today, we are firmly on the path of progress. But development is
                also accompanied by social scourges that result from the
                influence of modern ways. The changes that accompany
                modernization can have a traumatic effect on the lives of our
                children who are most vulnerable. A few negative manifestations
                of these changes are the increase in the cases of juvenile
                delinquents, drug abuse, and prostitution. And in this context
                the Youth Development Fund can play a vital role in
                supplementing the efforts of the Royal Government to ensure our
                children&apos;s welfare and protection. We need to act now to
                rehabilitate those children who are already in the clutches of
                social ills and work toward preventive measures to remove the
                conditions that breed such problems.
              </p>
              <p>
                As a caring society, we cannot abandon these children. We have
                to work toward their rehabilitation so that they may once again
                lead healthy and productive lives. We want to launch aggressive
                campaigns to root out the sources of these problems. Children
                need to be provided with healthy and useful alternatives in
                life. The establishment of recreation centers where children can
                engage in supervised extracurricular activities and have access
                to professional counselors can play an instrumental role in
                their wholesome development. We have a large youth population
                whose development is crucial and should be sustained in the face
                of financial constraints. The vision of the Bhutan Youth
                Development Fund is to ensure a better today and bright tomorrow
                for the youth of Bhutan. Guided by this vision, we are committed
                to raising resources that will enable us to sustain youth
                development programmes and projects. I know that with the
                support of our friends in Bhutan and around the world, the task
                will not be difficult.
              </p>
              <footer className="border-t border-[#d7cabc] pt-4 text-sm leading-6">
                <strong>
                  Her Majesty the Queen Mother Ashi Tseyring Pem Wangchuck,
                  President of the Bhutan Youth Development Fund
                </strong>
                <span className="mt-1 block text-[#625950]">
                  At the launch of the Bhutan Youth Development Fund, Thimphu,
                  16 June 1999
                </span>
              </footer>
            </div>
          </div>
        </section>
        <section
          aria-label="Message from the Vice President of YDF"
          className="bg-white px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
        >
          <div className="mx-auto grid w-full max-w-6xl items-start gap-10 lg:min-h-[calc(100svh-8rem)] lg:grid-cols-[minmax(0,1.5fr)_minmax(280px,0.78fr)] lg:gap-16">
            <div className="space-y-5 text-base leading-8 text-[#50473d]">
              <p className="text-sm leading-6 font-medium text-[#765331]">
                A message from the Vice President of YDF
              </p>
              <p>
                I am happy to be a part of this noble and inspiring initiative
                founded on the principles of ensuring overall happiness and
                well-being of our young people. For over 14 years, the Bhutan
                Youth Development Fund (YDF) has tirelessly worked to make a
                difference in the lives of many Bhutanese youth – from giving
                disadvantaged children and young people quality education to
                providing rehabilitation and treatment services for drug
                dependents. YDF has been in the forefront to ensure that needs
                of every young people are being met.
              </p>
              <p>
                Our new website has been designed to reflect the work that YDF
                does. As you go through our website you will learn and recognize
                the impact our programs and projects have made. YDF has a huge
                responsibility to reach out and enrich the lives of our youth in
                Bhutan. To ensure that our future is in the hands of responsible
                and productive citizens, YDF recognizes that young people are
                partners and important stakeholders in this development goal.
              </p>
              <p>
                When I see young boys and girls going through difficulties in
                life and having shared personal stories and moments together, it
                gives me immense joy and satisfaction having played a small part
                in their road to recovery. Seeing them succeed in life inspires
                me to commit to YDF.
              </p>
              <p>
                YDF will continue to work to ensure that every youth and child
                gets the chance to have a meaningful life. I hope that our
                partners and stakeholders will continue to provide us with the
                support and help needed to achieve our vision and mission.
              </p>
              <footer className="border-t border-[#e5d8c8] pt-4 text-sm leading-6">
                Her Royal Highness Ashi Chimi Yangzom Wangchuck, Vice President,
                Bhutan Youth Development Fund
              </footer>
            </div>

            <figure className="mx-auto w-full max-w-md lg:sticky lg:top-28 lg:mx-0">
              <div className="relative aspect-[4/5] overflow-hidden rounded-xl">
                <Image
                  src={vicePresidentPortrait}
                  alt="Her Royal Highness Ashi Chimi Yangzom Wangchuck, Vice President of YDF"
                  fill
                  sizes="(max-width: 1023px) 100vw, 38vw"
                  className="object-cover object-[center_24%]"
                />
              </div>
              <figcaption className="mt-3 text-sm leading-6 text-[#625950]">
                Her Royal Highness Ashi Chimi Yangzom Wangchuck,
                <br />
                Vice President of YDF
              </figcaption>
            </figure>
          </div>
        </section>
        <UpcomingEventsSection />
        <BhutanMap />
        <AboutYviaSection />
        <ProgrammesSection />
        <GetInvolvedSection />
        <YdfSection />
        <ScrollingTestimonialsSection />
        <CoordinatorsSection />
        <ClosingCtaSection />
      </main>
      <Footer />
    </>
  )
}
