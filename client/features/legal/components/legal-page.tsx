import type { ReactNode } from "react"
import Link from "next/link"

import { Footer } from "@/components/footer"
import { publicPageFont } from "@/features/landing/public-page-font"
import publicPageStyles from "@/features/landing/public-page.module.css"
import { cn } from "@/lib/utils"
import { legalContact, legalEffectiveDate } from "../legal-details"
import { LegalContents } from "./legal-contents"

export type LegalSection = { id: string; title: string; body: ReactNode }

export function LegalPage({
  title,
  introduction,
  summary,
  sections,
  related,
}: {
  title: string
  introduction: string
  summary: readonly string[]
  sections: readonly LegalSection[]
  related: { label: string; href: string }
}) {
  return (
    <>
      <main
        className={cn(
          publicPageFont.variable,
          publicPageStyles.publicPage,
          "-mt-20 bg-card px-4 pt-40 pb-20 text-foreground sm:px-6 sm:pt-48 sm:pb-28 lg:px-8"
        )}
      >
        <div className="mx-auto grid w-full max-w-5xl gap-12 lg:grid-cols-[minmax(0,1fr)_14rem] lg:gap-20">
          <article className="max-w-[68ch] min-w-0">
            <header>
              <h1 className="text-4xl font-semibold sm:text-5xl">{title}</h1>
              <p className="mt-5 text-lg leading-8 text-muted-foreground">
                {introduction}
              </p>
              <p className="mt-4 text-sm text-muted-foreground">
                Effective {legalEffectiveDate}
              </p>
            </header>

            <section
              aria-labelledby="legal-summary"
              className="mt-10 rounded-2xl bg-muted/60 p-6 sm:p-8"
            >
              <h2 id="legal-summary" className="text-xl font-semibold">
                The short version
              </h2>
              <ul className="mt-4 list-disc space-y-2 pl-5 leading-7 marker:text-muted-foreground">
                {summary.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
              <p className="mt-4 text-sm leading-6 text-muted-foreground">
                This summary is here to help. The full text below is what
                applies.
              </p>
            </section>

            {sections.map(({ id, title: heading, body }, index) => (
              <section
                key={id}
                id={id}
                aria-labelledby={`${id}-title`}
                className="scroll-mt-16 pt-12"
              >
                <h2 id={`${id}-title`} className="text-2xl font-semibold">
                  {index + 1}. {heading}
                </h2>
                <div className="mt-4 space-y-4 leading-7 [&_a]:font-medium [&_a]:underline [&_a]:underline-offset-4 [&_h3]:pt-2 [&_h3]:font-semibold [&_li]:pl-1 [&_ul]:list-disc [&_ul]:space-y-2 [&_ul]:pl-5 [&_ul]:marker:text-muted-foreground">
                  {body}
                </div>
              </section>
            ))}

            <p className="mt-14 text-sm text-muted-foreground">
              See also our{" "}
              <Link
                href={related.href}
                className="font-medium text-foreground underline underline-offset-4"
              >
                {related.label}
              </Link>
              .
            </p>
          </article>

          <aside className="hidden lg:block">
            <div className="sticky top-28">
              <LegalContents
                sections={sections.map(({ id, title: heading }) => ({
                  id,
                  title: heading,
                }))}
              />
            </div>
          </aside>
        </div>
      </main>
      <Footer />
    </>
  )
}

/** Term and explanation pairs, easier to scan than a table on a phone. */
export function LegalDefinitions({
  items,
}: {
  items: readonly { term: string; detail: ReactNode }[]
}) {
  return (
    <dl className="divide-y divide-border border-y border-border">
      {items.map(({ term, detail }) => (
        <div
          key={term}
          className="grid gap-1 py-4 sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-6"
        >
          <dt className="font-medium">{term}</dt>
          <dd className="text-muted-foreground">{detail}</dd>
        </div>
      ))}
    </dl>
  )
}

export function LegalContactDetails() {
  return (
    <address className="leading-7 not-italic">
      {legalContact.organization}
      <br />
      {legalContact.address}
      <br />
      Email: <a href={`mailto:${legalContact.email}`}>{legalContact.email}</a>
      <br />
      Phone: <a href={legalContact.phoneHref}>{legalContact.phone}</a>
    </address>
  )
}
