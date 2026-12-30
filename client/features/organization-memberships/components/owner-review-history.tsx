import {
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
} from "@/components/ui/accordion"
import { WorkflowTimeline } from "@/features/management/components/workflow-ui"
import type {
  RelatedDetails,
  WorkflowAction,
} from "@/features/management/lib/workflow"
import { organizationDate } from "../api/owner-api"

export function OwnerReviewHistory({
  actions,
  people,
  title = "Request history",
  showActors = false,
  collapsible = false,
}: {
  actions: WorkflowAction[]
  people?: RelatedDetails["people"]
  title?: string
  showActors?: boolean
  collapsible?: boolean
}) {
  if (!actions.length) return null
  const entries = (
    <WorkflowTimeline
      actions={actions}
      people={people}
      newestFirst
      showActors={showActors}
      formatEventDate={organizationDate}
    />
  )
  return collapsible ? (
    <Accordion className="rounded-xl border bg-card px-4">
      <AccordionItem value="history">
        <AccordionTrigger>{title}</AccordionTrigger>
        <AccordionContent className="pb-4">{entries}</AccordionContent>
      </AccordionItem>
    </Accordion>
  ) : (
    <section className="space-y-4 border-t pt-5">
      <h2 className="font-medium">{title}</h2>
      {entries}
    </section>
  )
}
