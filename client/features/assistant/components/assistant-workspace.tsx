"use client"

import {
  useEffect,
  useCallback,
  useLayoutEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react"
import {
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
import { useAssistantSession } from "./assistant-session"
import { AssistantMarkdown } from "./assistant-markdown"
import { AssistantShortlisting } from "./assistant-shortlisting"
import { VimoIcon } from "./vimo-icon"
import { VimoReply, VimoThinking } from "./vimo-reply"
import { ConversationHistory } from "./conversation-history"
import {
  shortlistProposal,
  type ShortlistChatHandle,
} from "@/features/volunteer-shortlisting/components/find-with-vimo"
import { SelectionChatResult } from "@/features/volunteer-shortlisting/components/selection-chat-result"
import { CriteriaList } from "@/features/volunteer-shortlisting/components/auto-selection"

const suggestions = [
  "Help me shortlist volunteers.",
  "How do I create an event?",
  "Explain volunteer onboarding.",
  "How do I review an event report?",
]

const reportSuggestions = {
  activity: [
    "Compare participation with the previous period.",
    "Which activity reports need evidence?",
  ],
  yvia: [
    "Summarize the achievements and challenges.",
    "Draft a Y-VIA briefing with sources.",
  ],
  upshift: [
    "What support was requested and received?",
    "Summarize this month's UPSHIFT check-ins.",
  ],
  work_plan: [
    "What is overdue in this plan?",
    "Which completed actions have approved activity evidence?",
  ],
}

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
    shortlistContext,
    setShortlistContext,
    reportContext,
    pageReportContext,
    setReportContext,
  } = useAssistantSession()
  const pathname = usePathname()
  const activeReport =
    reportContext?.pathname === pathname
      ? pageReportContext?.pathname === pathname
        ? pageReportContext.context
        : reportContext.context
      : undefined
  const shortlistChat = useRef<ShortlistChatHandle>(null)
  const [pendingShortlistRequest, setPendingShortlistRequest] = useState<
    string | null
  >(null)
  const [shortlistComposer, setShortlistComposer] = useState({
    busy: false,
    disabled: false,
    active: false,
    shortlistId: undefined as string | undefined,
  })
  const updateShortlistComposer = useCallback(
    (state: {
      busy: boolean
      disabled: boolean
      active: boolean
      shortlistId: string | undefined
    }) => {
      setShortlistComposer(state)
    },
    []
  )
  const [historyOpen, setHistoryOpen] = useState(false)
  const [dismissedShortlisting, setDismissedShortlisting] = useState<{
    conversationId: string
    markerId: string | undefined
  } | null>(null)
  const composer = useRef<HTMLTextAreaElement>(null)
  const [shortlistComposerHost, setShortlistComposerHost] =
    useState<HTMLDivElement | null>(null)
  const conversation = useRef<HTMLDivElement>(null)
  const followResponse = useRef(true)
  const olderAnchor = useRef<{ height: number; top: number } | null>(null)
  const lastContent = assistant.messages.at(-1)?.content
  const shortlistMarker = assistant.messages.findLastIndex(
    (message) =>
      message.capability === "volunteer_shortlisting" &&
      message.status === "complete"
  )
  const markerId = assistant.messages[shortlistMarker]?.id
  const shortlistingDismissed =
    !shortlistContext &&
    dismissedShortlisting?.conversationId === assistant.conversationId &&
    dismissedShortlisting.markerId === markerId
  const replayId =
    shortlistContext ??
    assistant.messages.findLast((message) => message.shortlist)?.shortlist?.id
  const replaySteps = assistant.messages.flatMap((message) =>
    message.shortlist && message.shortlist.id === replayId
      ? [message.shortlist]
      : []
  )
  const lastRunIndex = replaySteps.findLastIndex((step) => !!step.run)
  const replayIntent = replaySteps
    .slice(lastRunIndex + 1)
    .findLast((step) => !!step.intent)?.intent
  const latestCriteriaStep = replaySteps
    .slice(lastRunIndex + 1)
    .findLast((step) => step.kind === "criteria")
  const replayClarification = latestCriteriaStep?.clarification
  const shortlistHistory = {
    reference: assistant.shortlistReference,
    saved: assistant.shortlistSaved,
  }
  const composerBlocked =
    assistant.loading || assistant.loadError || assistant.respondingElsewhere
  const shortlistActive = !activeReport && shortlistComposer.active
  const shortlistBlocked =
    !activeReport && (shortlistComposer.busy || shortlistComposer.disabled)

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

  function send(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault()
    if (shortlistActive && shortlistChat.current) {
      if (shortlistChat.current.submit(prompt)) {
        followResponse.current = true
        setPrompt("")
      }
      return
    }
    if (assistant.send(prompt, undefined, activeReport)) {
      setPendingShortlistRequest(prompt.trim())
      followResponse.current = true
      setPrompt("")
    }
  }
  function reset() {
    olderAnchor.current = null
    followResponse.current = true
    assistant.reset()
    setPendingShortlistRequest(null)
    setShortlistContext(null)
    setShortlistComposer({
      busy: false,
      disabled: false,
      active: false,
      shortlistId: undefined,
    })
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
    setPendingShortlistRequest(null)
    setShortlistContext(null)
    setShortlistComposer({
      busy: false,
      disabled: false,
      active: false,
      shortlistId: undefined,
    })
    setCopiedId(null)
    followResponse.current = true
    setHistoryOpen(false)
  }
  const conversationBusy = assistant.busy || shortlistBlocked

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
            followResponse.current =
              element.scrollHeight - element.scrollTop - element.clientHeight <
              100
          }}
          role="log"
          aria-label="Assistant conversation"
          aria-live="polite"
          aria-relevant="additions"
          aria-busy={assistant.busy || assistant.loading}
          className="min-h-0 flex-1 [scrollbar-width:none] overflow-y-auto overscroll-contain px-4 sm:px-7 [&::-webkit-scrollbar]:hidden"
        >
          {(assistant.loading &&
            !assistant.messages.length &&
            !shortlistContext) ||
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
          ) : !assistant.messages.length && !shortlistContext ? (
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
                  : "Get help using VMIS or shortlist volunteers."}
              </p>
              <div className="mt-6 grid w-full max-w-[620px] grid-cols-2 gap-2 text-left sm:gap-3">
                {(activeReport
                  ? reportSuggestions[activeReport.dataset]
                  : suggestions
                ).map((suggestion) => (
                  <Button
                    key={suggestion}
                    variant="outline"
                    className="h-auto min-w-0 justify-start py-3 text-left font-normal whitespace-normal"
                    onClick={() => {
                      setPrompt(suggestion)
                      composer.current?.focus()
                    }}
                  >
                    {suggestion}
                  </Button>
                ))}
              </div>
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
                  message.hidden ? null : (
                    <article
                      key={message.id}
                      aria-label="Your message"
                      className="ml-auto max-w-[90%] sm:max-w-[80%]"
                    >
                      <div className="rounded-2xl rounded-tr-md bg-muted/70 px-4 py-3 text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
                        {message.content}
                      </div>
                    </article>
                  )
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
                    ) : message.status === "streaming" ? (
                      <VimoThinking startedAt={message.startedAt} />
                    ) : null}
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
                    {message.shortlist?.run && (
                      <SelectionChatResult
                        id={message.shortlist.id}
                        run={message.shortlist.run}
                      />
                    )}
                    {message.shortlist?.labels &&
                      !(
                        shortlistActive &&
                        message.shortlist.id ===
                          shortlistComposer.shortlistId &&
                        latestCriteriaStep?.intent &&
                        message.shortlist === latestCriteriaStep
                      ) && <CriteriaList labels={message.shortlist.labels} />}
                  </VimoReply>
                )
              )}
              {(shortlistContext ||
                (shortlistMarker >= 0 && !shortlistingDismissed)) &&
                !activeReport && (
                  <AssistantShortlisting
                    key={`${assistant.conversationId}:${shortlistContext ?? "general"}`}
                    history={shortlistHistory}
                    initialShortlistId={replayId}
                    initialProposal={
                      replayIntent ? shortlistProposal(replayIntent) : undefined
                    }
                    initialClarification={replayClarification}
                    initialUnresolved={
                      !!latestCriteriaStep && !latestCriteriaStep.intent
                    }
                    initialPreview={
                      replaySteps.findLast((step) => step.kind !== "note")
                        ?.policy
                    }
                    shownRunId={replaySteps[lastRunIndex]?.run?.id}
                    initialRequest={
                      !replayId &&
                      pendingShortlistRequest ===
                        assistant.messages[shortlistMarker - 1]?.content.trim()
                        ? (pendingShortlistRequest ?? undefined)
                        : undefined
                    }
                    chatRef={shortlistChat}
                    onComposerState={updateShortlistComposer}
                    onGeneralRequest={(text) => assistant.send(text)}
                    composerHost={shortlistComposerHost}
                    workspaceVisible={visible}
                    busy={assistant.busy || shortlistBlocked}
                    onDismiss={() => {
                      setDismissedShortlisting({
                        conversationId: assistant.conversationId,
                        markerId,
                      })
                      setShortlistContext(null)
                      setShortlistComposer({
                        busy: false,
                        disabled: false,
                        active: false,
                        shortlistId: undefined,
                      })
                      setPendingShortlistRequest(null)
                      requestAnimationFrame(() => composer.current?.focus())
                    }}
                  />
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
        <div className="mx-auto w-full max-w-[816px] shrink-0 px-4 pt-3 pb-4 sm:px-7">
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
          <div ref={setShortlistComposerHost} className="mb-2 empty:hidden" />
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
                disabled={assistant.busy || composerBlocked || shortlistBlocked}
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
                    disabled={
                      !prompt.trim() || composerBlocked || shortlistBlocked
                    }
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
