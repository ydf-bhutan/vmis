import Link from "next/link"
import { ArrowLeft, ClipboardList } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { CoordinatorApplicantGate } from "../components/coordinator-applicant-gate"
import { CoordinatorApplicationForm } from "../components/coordinator-application-form"
import type { CoordinatorKind } from "../types/coordinator-application"

export function CoordinatorApplicationEditorPage({
  kind,
}: {
  kind: CoordinatorKind
}) {
  return (
    <main className="mx-auto w-full max-w-[900px] space-y-6 p-5 sm:p-7 lg:p-8">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/my-coordinator-applications" />}
        variant="outline"
        size="sm"
      >
        <ArrowLeft className="size-4" /> My applications
      </Button>
      <header>
        <PageTitle icon={ClipboardList}>
          {kind === "cluster" ? "Cluster" : "Dzongkhag"} coordinator application
        </PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Complete and submit the form, or save it and return later. An
          appointment begins only after approval.
        </p>
      </header>
      <CoordinatorApplicantGate>
        <CoordinatorApplicationForm key={kind} kind={kind} />
      </CoordinatorApplicantGate>
    </main>
  )
}
