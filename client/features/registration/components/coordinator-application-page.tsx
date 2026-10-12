import { Footer } from "@/components/footer"
import { InnerPageHero } from "@/components/inner-page-hero"
import { CoordinatorApplicationForm } from "@/features/registration/components/coordinator-application-form"
import { coordinatorPages } from "@/features/registration/data/coordinator-options"
import type { CoordinatorKind } from "@/features/registration/types/coordinator-application"

export function CoordinatorApplicationPage({
  kind,
}: {
  kind: CoordinatorKind
}) {
  const page = coordinatorPages[kind]
  return (
    <>
      <main>
        <InnerPageHero
          id="coordinator-application-title"
          eyebrow={page.eyebrow}
          title={page.title}
          accent={page.accent}
          description={page.description}
          className="pb-10 sm:pb-12 [&_h1]:text-3xl sm:[&_h1]:text-4xl [&_span.text-primary-text]:text-inherit"
        />
        <section
          aria-label={`${page.label} application form`}
          className="min-h-[680px] bg-card px-5 py-12 text-card-foreground sm:py-16"
        >
          <CoordinatorApplicationForm kind={kind} />
        </section>
      </main>
      <Footer />
    </>
  )
}
