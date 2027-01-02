"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useMutation } from "@tanstack/react-query"
import { ArrowLeft, MessageCircleQuestion, SearchX } from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { AssistantMarkdown } from "@/features/assistant/components/assistant-markdown"
import { askKnowledge } from "../api/knowledge-api"
import { pagesLabel } from "../lib/wording"
import type { QuestionResult } from "../types/knowledge"

const base = "/dashboard/knowledge-base"

export function TryQuestionPage() {
  const [question, setQuestion] = useState("")
  const ask = useMutation({
    mutationFn: (value: string) => askKnowledge(value),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    const value = question.trim()
    if (value.length > 1 && !ask.isPending) ask.mutate(value)
  }

  return (
    <main className="w-full p-5 sm:p-7 lg:p-8">
      <div className="mx-auto w-full max-w-[900px]">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href={base} />}
        >
          <ArrowLeft aria-hidden="true" />
          Back
        </Button>
        <PageTitle icon={MessageCircleQuestion} className="mt-6">
          Try a question
        </PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          See which published documents and platform guides Vimo finds for a
          question.
        </p>

        <form className="mt-8 grid gap-2" onSubmit={submit}>
          <Label htmlFor="knowledge-question">Question</Label>
          <div className="flex min-w-0 flex-col gap-2 sm:flex-row">
            <Input
              id="knowledge-question"
              value={question}
              maxLength={500}
              autoComplete="off"
              enterKeyHint="search"
              placeholder="For example, how long can we borrow a projector?"
              onChange={(event) => setQuestion(event.target.value)}
              className="min-w-0 bg-card sm:w-auto sm:flex-1"
            />
            <Button
              type="submit"
              loading={ask.isPending}
              disabled={ask.isPending || question.trim().length < 2}
            >
              Find
            </Button>
          </div>
        </form>

        <div className="mt-8" aria-live="polite">
          {ask.isPending ? (
            <div
              role="status"
              aria-label="Searching documents"
              className="space-y-3"
            >
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : ask.isError ? (
            <div role="alert" className="rounded-lg border bg-card p-5">
              <p>{ask.error.message}</p>
              <Button
                variant="outline"
                className="mt-3"
                onClick={() => ask.mutate(ask.variables)}
              >
                Retry
              </Button>
            </div>
          ) : (
            ask.data && <Results key={ask.submittedAt} result={ask.data} />
          )}
        </div>
      </div>
    </main>
  )
}

function Results({ result }: { result: QuestionResult }) {
  if (!result.sections.length && !result.guides.length)
    return (
      <EmptyState
        icon={SearchX}
        title="Nothing found"
        description="No published document or guide mentions this. Vimo would say that it does not know."
      />
    )
  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-base font-semibold">What Vimo finds</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Documents come first, then platform guides. A part listed here may
          still not answer the question.
        </p>
      </div>
      {!result.by_meaning && (
        <Alert role="status">
          <AlertDescription>
            Only matching words were compared, because search by meaning is not
            available now. Results may be weaker than usual.
          </AlertDescription>
        </Alert>
      )}
      <Accordion
        defaultValue={[(result.sections.at(0) ?? result.guides[0]).id]}
        className="overflow-hidden rounded-lg border bg-card"
      >
        {result.sections.map((section) => {
          const pages = pagesLabel(section.page_start, section.page_end)
          return (
            <AccordionItem key={section.id} value={section.id}>
              <AccordionTrigger className="px-4 hover:no-underline sm:px-6">
                <span className="min-w-0 [overflow-wrap:anywhere]">
                  <span className="block">
                    {section.headings.at(-1) ?? "Introduction"}
                  </span>
                  <span className="mt-0.5 block text-xs font-normal text-muted-foreground">
                    {[section.title, pages].filter(Boolean).join(" · ")}
                  </span>
                </span>
              </AccordionTrigger>
              <AccordionContent className="space-y-4 px-4 sm:px-6">
                <AssistantMarkdown content={section.content} />
                <Button
                  variant="outline"
                  size="sm"
                  nativeButton={false}
                  render={<Link href={`${base}/${section.document_id}`} />}
                >
                  Open document
                </Button>
              </AccordionContent>
            </AccordionItem>
          )
        })}
        {result.guides.map((guide) => (
          <AccordionItem key={guide.id} value={guide.id}>
            <AccordionTrigger className="px-4 hover:no-underline sm:px-6">
              <span className="min-w-0 [overflow-wrap:anywhere]">
                <span className="block">{guide.title}</span>
                <span className="mt-0.5 block text-xs font-normal text-muted-foreground">
                  Platform guide
                </span>
              </span>
            </AccordionTrigger>
            <AccordionContent className="space-y-4 px-4 sm:px-6">
              <AssistantMarkdown content={guide.content} />
              <Button
                variant="outline"
                size="sm"
                nativeButton={false}
                render={
                  <Link
                    href={`${base}/guides/${encodeURIComponent(guide.id)}`}
                  />
                }
              >
                Open guide
              </Button>
            </AccordionContent>
          </AccordionItem>
        ))}
      </Accordion>
    </div>
  )
}
