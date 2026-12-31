"use client"

import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react"
import {
  ArrowDown,
  ArrowUp,
  Check,
  Copy,
  History,
  MessageSquarePlus,
  Square,
} from "lucide-react"
import { toast } from "sonner"
import { cn } from "cn"
import { usePathname } from "next/navigation"
import { Button } from "@/components/ui/button"
import {
  Popover,
  PopoverContent,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
} from "@/components/ui/accordion"
import { Label } from "@/components/ui/label"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupTextarea,
} from "@/components/ui/input-group"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { suggestionsFor } from "../lib/suggestions"
import { useAssistantSession } from "./assistant-session"
import { AssistantMarkdown } from "./assistant-markdown"
import { ActionCard } from "./action-card"
import { VimoIcon } from "./vimo-icon"
import { VimoReply, VimoThinking } from "./vimo-reply"
import { ConversationHistory } from "./conversation-history"

const reportLabels = {
  activity: "Activity reports",
  yvia: "Y-VIA progress",
  upshift: "UPSHIFT",
  work_plan: "Annual Work Plan",
}

export function AssistantWorkspace({
  compact = false,
  actions,
  visible = true,
}: {
  compact?: boolean
  actions?: ReactNode
  visible?: boolean
}) {
  const {
    assistant,
    prompt,
    setPrompt,
    resetOpen,
    setResetOpen,
    copiedId,
    setCopiedId,
    reportContext,
    pageReportContext,
    setReportContext,
  } = useAssistantSession()
  const pathname = usePathname()
  const { can } = usePermissions()
  const suggestions = suggestionsFor(pathname, can)
  const activeReport =
    reportContext?.pathname === pathname
      ? pageReportContext?.pathname === pathname
        ? pageReportContext.context
        : reportContext.context
      : undefined
  const [historyOpen, setHistoryOpen] = useState(false)
  const [awayFromLatest, setAwayFromLatest] = useState(false)
  const composer = useRef<HTMLTextAreaElement>(null)
  const conversation = useRef<HTMLDivElement>(null)
  const followResponse = useRef(true)
  const olderAnchor = useRef<{ height: number; top: number } | null>(null)
  const lastContent = assistant.messages.at(-1)?.content
  const composerBlocked =
    assistant.loading || assistant.loadError || assistant.respondingElsewhere

  useLayoutEffect(() => {
    const element = conversation.current
    const anchor = olderAnchor.current
    if (!element || !anchor || assistant.loadingOlder) return
    olderAnchor.current = null
    element.scrollTop = anchor.top + element.scrollHeight - anchor.height
  }, [assistant.loadingOlder, assistant.messages.length])

  useEffect(() => {
    const element = conversation.current
    if (element && followResponse.current)
      element.scrollTop = element.scrollHeight
  }, [assistant.messages.length, lastContent])

  function submit(text: string) {
    // The server turns known dashboard pages into context; others are ignored.
    const pagePath = pathname.startsWith("/dashboard") ? pathname : undefined
    if (assistant.send(text, { reportContext: activeReport, pagePath })) {
      followResponse.current = true
      return true
    }
    return false
  }
  function send(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault()
    if (submit(prompt)) setPrompt("")
  }
  function reset() {
    olderAnchor.current = null
    followResponse.current = true
    assistant.reset()
    setPrompt("")
    setCopiedId(null)
    setResetOpen(false)
    composer.current?.focus()
  }
  async function copy(id: string, text: string) {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedId(id)
      toast.success("Response copied")
    } catch {
      toast.error("Copy is unavailable. Select the text to copy it.")
    }
  }
  function selectConversation(id: string) {
    olderAnchor.current = null
    assistant.selectConversation(id)
    setCopiedId(null)
    followResponse.current = true
    setHistoryOpen(false)
  }
  const conversationBusy = assistant.busy

  return (
    <section
      aria-label="Vimo workspace"
      className="flex min-h-0 min-w-0 flex-1"
    >
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <div
          className={cn(
            "flex h-11 shrink-0 items-center justify-between gap-2 border-b bg-card/70",
            compact ? "px-3" : "px-4 sm:px-7"
          )}
        >
          <h1 className="sr-only">Vimo</h1>
          <div className="flex min-w-0 items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={conversationBusy}
              onClick={() => {
                setHistoryOpen(false)
                if (prompt.trim()) setResetOpen(true)
                else reset()
              }}
            >
              <MessageSquarePlus aria-hidden="true" />
              New chat
            </Button>
            <Popover
              open={historyOpen && visible}
              onOpenChange={setHistoryOpen}
            >
              <PopoverTrigger
                render={<Button variant="ghost" size="sm" />}
                aria-label="Conversation history"
                title="Conversation history"
              >
                <History aria-hidden="true" />
                History
              </PopoverTrigger>
              <PopoverContent
                align="start"
                sideOffset={8}
                className="max-h-[min(28rem,var(--available-height))] w-[min(23rem,calc(100vw-1.5rem))]"
              >
                <PopoverTitle className="sr-only">
                  Conversation history
                </PopoverTitle>
                <ConversationHistory
                  ownerId={assistant.ownerId}
                  open={historyOpen && visible}
                  currentId={assistant.conversationId}
                  busy={conversationBusy}
                  onSelect={selectConversation}
                  onDelete={(id) => {
                    if (id === assistant.conversationId) reset()
                  }}
                />
              </PopoverContent>
            </Popover>
          </div>
          <div className="flex shrink-0 items-center gap-1">{actions}</div>
        </div>
        <div
          ref={conversation}
          onScroll={(event) => {
            const element = event.currentTarget
            const atLatest =
              element.scrollHeight - element.scrollTop - element.clientHeight <
              100
            followResponse.current = atLatest
            setAwayFromLatest(!atLatest)
          }}
          role="log"
          aria-label="Assistant conversation"
          aria-live="polite"
          aria-relevant="additions"
          aria-busy={assistant.busy || assistant.loading}
          className="min-h-0 flex-1 [scrollbar-width:none] overflow-y-auto overscroll-contain px-4 sm:px-7 [&::-webkit-scrollbar]:hidden"
        >
          {(assistant.loading && !assistant.messages.length) ||
          assistant.loadError ? (
            <div
              className="mx-auto max-w-[760px] space-y-2 py-8 text-sm text-muted-foreground"
              role="status"
            >
              <p>
                {assistant.loading
                  ? "Loading conversation…"
                  : "Could not load this conversation."}
              </p>
              {assistant.loadError && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => void assistant.reload()}
                >
                  Retry
                </Button>
              )}
            </div>
          ) : !assistant.messages.length ? (
            <div className="mx-auto flex min-h-full max-w-[720px] flex-col items-center justify-center py-6 text-center">
              <VimoIcon className={compact ? "size-12" : "size-14"} />
              <h2
                className={cn(
                  "mt-2 font-medium tracking-tight",
                  compact ? "text-2xl" : "text-[1.625rem] sm:text-[2.125rem]"
                )}
              >
                How can I help today?
              </h2>
              <p className="mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
                {activeReport
                  ? "Ask a question about the selected reports."
                  : "Ask about your events, service hours, notifications or how to use VMIS. I'll ask before changing anything."}
              </p>
              {!activeReport && suggestions.length > 0 && (
                <div className="@container mt-6 w-full max-w-xl">
                  <ul
                    aria-label="Suggested questions"
                    className="grid gap-2 @md:grid-cols-2"
                  >
                    {suggestions.map(({ text, icon: Icon }) => (
                      <li key={text} className="flex">
                        <Button
                          variant="outline"
                          className="h-auto w-full justify-start gap-3 px-3 py-3 text-left font-normal whitespace-normal"
                          disabled={composerBlocked}
                          onClick={() => submit(text)}
                        >
                          <Icon
                            aria-hidden="true"
                            className="text-muted-foreground"
                          />
                          {text}
                        </Button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ) : (
            <div className="mx-auto max-w-[760px] space-y-7 py-8">
              {assistant.hasOlder && (
                <div className="text-center">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={assistant.loadingOlder || assistant.busy}
                    onClick={() => {
                      const element = conversation.current
                      if (element)
                        olderAnchor.current = {
                          height: element.scrollHeight,
                          top: element.scrollTop,
                        }
                      followResponse.current = false
                      void assistant.loadOlder()
                    }}
                  >
                    {assistant.loadingOlder
                      ? "Loading…"
                      : assistant.olderError
                        ? "Retry loading earlier messages"
                        : "Load earlier messages"}
                  </Button>
                </div>
              )}
              {assistant.messages.map((message) =>
                message.role === "user" ? (
                  <article
                    key={message.id}
                    aria-label="Your message"
                    className="ml-auto w-fit max-w-[90%] sm:max-w-[80%]"
                  >
                    <div className="rounded-2xl rounded-tr-md bg-muted/70 px-4 py-3 text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
                      {message.content}
                    </div>
                  </article>
                ) : (
                  <VimoReply
                    key={message.id}
                    startedAt={
                      message.status === "streaming" && message.content
                        ? message.startedAt
                        : undefined
                    }
                    durationMs={message.durationMs}
                  >
                    {message.status === "complete" && message.thinking && (
                      <Accordion>
                        <AccordionItem value="thinking">
                          <AccordionTrigger className="text-muted-foreground">
                            Thinking details
                          </AccordionTrigger>
                          <AccordionContent>
                            <AssistantMarkdown
                              content={message.thinking}
                              className="text-muted-foreground"
                            />
                          </AccordionContent>
                        </AccordionItem>
                      </Accordion>
                    )}
                    {message.content ? (
                      <AssistantMarkdown
                        content={message.content}
                        className="mt-2"
                      />
                    ) : null}
                    {message.status === "streaming" &&
                      (!message.content || message.progress) && (
                        <VimoThinking
                          label={message.progress}
                          startedAt={
                            message.content ? undefined : message.startedAt
                          }
                        />
                      )}
                    {message.status === "complete" && message.content && (
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        className="mt-2"
                        aria-label="Copy assistant response"
                        onClick={() => void copy(message.id, message.content)}
                      >
                        {copiedId === message.id ? <Check /> : <Copy />}
                      </Button>
                    )}
                    {message.actions?.map((action) => (
                      <ActionCard
                        key={action.id}
                        action={action}
                        onChange={assistant.updateAction}
                      />
                    ))}
                  </VimoReply>
                )
              )}
              {assistant.notice && (
                <div
                  role="status"
                  className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground"
                >
                  <span>{assistant.notice}</span>
                  {assistant.canRetry && (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={assistant.busy || composerBlocked}
                      onClick={() => {
                        if (assistant.retry()) followResponse.current = true
                      }}
                    >
                      Retry
                    </Button>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
        <div className="relative mx-auto w-full max-w-[816px] shrink-0 px-4 pt-3 pb-4 sm:px-7">
          {awayFromLatest && assistant.messages.length > 0 && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="absolute -top-8 left-1/2 -translate-x-1/2 bg-card shadow-sm"
              onClick={() => {
                const element = conversation.current
                if (element) element.scrollTop = element.scrollHeight
                followResponse.current = true
                setAwayFromLatest(false)
              }}
            >
              <ArrowDown aria-hidden="true" />
              Latest message
            </Button>
          )}
          {activeReport && (
            <div className="mb-2 flex items-center justify-between gap-2 rounded-xl border px-3 py-1.5 text-sm">
              <span>
                {reportLabels[activeReport.dataset]}
                {" · "}
                {activeReport.year ??
                  (activeReport.date_from === activeReport.date_to
                    ? activeReport.date_from
                    : `${activeReport.date_from} to ${activeReport.date_to}`)}
              </span>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => setReportContext(null)}
              >
                Clear report context
              </Button>
            </div>
          )}
          <form onSubmit={send} aria-label="Message the assistant">
            <Label htmlFor="assistant-message" className="sr-only">
              Your message
            </Label>
            <InputGroup className="rounded-2xl bg-card! opacity-100!">
              <InputGroupTextarea
                ref={composer}
                id="assistant-message"
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                placeholder="Ask Vimo…"
                maxLength={2000}
                disabled={composerBlocked}
                className="px-4 pt-4 text-base leading-6 md:text-sm"
                onKeyDown={(event) => {
                  if (
                    event.key === "Enter" &&
                    !event.shiftKey &&
                    !event.nativeEvent.isComposing
                  ) {
                    event.preventDefault()
                    send()
                  }
                }}
              />
              <InputGroupAddon
                align="block-end"
                className="justify-end px-3 pb-3"
              >
                {assistant.busy ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={assistant.stop}
                  >
                    <Square />
                    Stop
                  </Button>
                ) : (
                  <Button
                    type="submit"
                    size="icon"
                    aria-label="Send"
                    disabled={!prompt.trim() || composerBlocked}
                  >
                    <ArrowUp />
                  </Button>
                )}
              </InputGroupAddon>
            </InputGroup>
          </form>
        </div>
        <AlertDialog open={resetOpen} onOpenChange={setResetOpen}>
          <AlertDialogPortal>
            <AlertDialogBackdrop />
            <AlertDialogPopup>
              <AlertDialogTitle>Start a new conversation?</AlertDialogTitle>
              <AlertDialogDescription>
                Your unsent message will be discarded. Your current conversation
                will remain in your history.
              </AlertDialogDescription>
              <div className="flex flex-wrap justify-end gap-2">
                <Button variant="outline" onClick={() => setResetOpen(false)}>
                  Keep conversation
                </Button>
                <Button onClick={reset}>Start new conversation</Button>
              </div>
            </AlertDialogPopup>
          </AlertDialogPortal>
        </AlertDialog>
      </div>
    </section>
  )
}
