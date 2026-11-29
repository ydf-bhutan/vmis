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
  LoaderCircle,
  MessageSquarePlus,
  Pause,
  Play,
  Square,
} from "lucide-react"
import { toast } from "sonner"
import { cn } from "cn"
import { usePathname } from "next/navigation"
import { Button } from "@/components/ui/button"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"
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
import { useReducedMotionPreference } from "@/hooks/use-reduced-motion-preference"
import { useAssistantSession } from "./assistant-session"
import { AssistantMarkdown } from "./assistant-markdown"
import { AssistantShortlisting } from "./assistant-shortlisting"
import { VimoCompanion } from "./vimo-companion"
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
}: {
  compact?: boolean
  actions?: ReactNode
}) {
  const {
    assistant,
    motionEnabled,
    setMotionEnabled,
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
  })
  const updateShortlistComposer = useCallback(
    (state: { busy: boolean; disabled: boolean; active: boolean }) => {
      setShortlistComposer(state)
    },
    []
  )
  const reducedMotion = useReducedMotionPreference()
  const [historyOpen, setHistoryOpen] = useState(false)
  const composer = useRef<HTMLTextAreaElement>(null)
  const conversation = useRef<HTMLDivElement>(null)
  const followResponse = useRef(true)
  const olderAnchor = useRef<{ height: number; top: number } | null>(null)
  const lastContent = assistant.messages.at(-1)?.content
  const lastMessage = assistant.messages.at(-1)
  const replayStep =
    lastMessage?.capability === "volunteer_shortlisting"
      ? lastMessage.shortlist
      : undefined
  const replaySteps = replayStep
    ? assistant.messages.flatMap((message) =>
        message.shortlist?.id === replayStep.id ? [message.shortlist] : []
      )
    : []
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
  const clearShortlistOverlay = assistant.clearShortlistOverlay
  useEffect(() => clearShortlistOverlay, [clearShortlistOverlay])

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
    setShortlistComposer({ busy: false, disabled: false, active: false })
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
    setShortlistComposer({ busy: false, disabled: false, active: false })
    setCopiedId(null)
    followResponse.current = true
    setHistoryOpen(false)
  }
  const historyList = (
    <ConversationHistory
      ownerId={assistant.ownerId}
      open={historyOpen}
      currentId={assistant.conversationId}
      busy={assistant.busy}
      onSelect={selectConversation}
      onDelete={(id) => {
        if (id === assistant.conversationId) reset()
      }}
    />
  )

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
          <h1 className="truncate text-sm font-semibold">Vimo</h1>
          <div className="flex shrink-0 items-center gap-1">
            <Sheet open={historyOpen} onOpenChange={setHistoryOpen}>
              <SheetTrigger
                render={<Button variant="ghost" size="icon-sm" />}
                aria-label="Conversation history"
                title="Conversation history"
              >
                <History />
              </SheetTrigger>
              <SheetContent side="left" className="w-[min(20rem,85vw)]! gap-0">
                <SheetHeader>
                  <SheetTitle>Conversations</SheetTitle>
                  <SheetDescription className="sr-only">
                    Browse your saved Vimo conversations.
                  </SheetDescription>
                </SheetHeader>
                {historyList}
              </SheetContent>
            </Sheet>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={
                motionEnabled
                  ? "Pause companion animation"
                  : "Enable companion animation"
              }
              aria-pressed={motionEnabled && !reducedMotion}
              disabled={reducedMotion === true}
              onClick={() => setMotionEnabled((value) => !value)}
            >
              {motionEnabled ? (
                <Pause className="size-3.5" />
              ) : (
                <Play className="size-3.5" />
              )}
            </Button>
            <Button
              variant="ghost"
              size={compact ? "icon-sm" : "sm"}
              aria-label="New conversation"
              title="New conversation"
              disabled={assistant.busy}
              onClick={() => (prompt.trim() ? setResetOpen(true) : reset())}
            >
              <MessageSquarePlus className="size-4" />
              <span className={compact ? "sr-only" : "hidden sm:inline"}>
                New chat
              </span>
            </Button>
            {actions}
          </div>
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
          className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 sm:px-7"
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
              <VimoCompanion motionEnabled={motionEnabled} compact={compact} />
              <h2
                className={cn(
                  "mt-2 font-medium tracking-tight",
                  compact ? "text-2xl" : "text-[26px] sm:text-[34px]"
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
              {assistant.messages.map((message, index) =>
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
                  <article
                    key={message.id}
                    aria-label="Assistant response"
                    className="flex min-w-0 gap-3"
                  >
                    <VimoCompanion
                      state={
                        message.status === "streaming" ? "working" : "complete"
                      }
                      compact
                      motionEnabled={motionEnabled}
                    />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold">Vimo</p>
                      {message.thinking && (
                        <Accordion>
                          <AccordionItem value="thinking">
                            <AccordionTrigger className="text-muted-foreground">
                              Thinking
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
                        <p
                          role="status"
                          className="mt-2 flex items-center gap-2 text-sm text-muted-foreground"
                        >
                          <LoaderCircle className="size-4 animate-spin motion-reduce:animate-none" />
                          Thinking…
                        </p>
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
                      {message.shortlist?.labels && (
                        <CriteriaList labels={message.shortlist.labels} />
                      )}
                      {message.capability === "volunteer_shortlisting" &&
                        message.status === "complete" &&
                        index === assistant.messages.length - 1 &&
                        !shortlistContext &&
                        !activeReport && (
                          <AssistantShortlisting
                            key={assistant.conversationId}
                            history={shortlistHistory}
                            initialShortlistId={replayStep?.id}
                            initialProposal={
                              replayIntent
                                ? shortlistProposal(replayIntent)
                                : undefined
                            }
                            initialClarification={replayClarification}
                            initialUnresolved={
                              !!latestCriteriaStep && !latestCriteriaStep.intent
                            }
                            shownRunId={replaySteps[lastRunIndex]?.run?.id}
                            chatRef={
                              !shortlistContext &&
                              index === assistant.messages.length - 1
                                ? shortlistChat
                                : undefined
                            }
                            onComposerState={
                              !shortlistContext &&
                              index === assistant.messages.length - 1
                                ? updateShortlistComposer
                                : undefined
                            }
                            initialRequest={
                              !shortlistContext &&
                              index === assistant.messages.length - 1 &&
                              pendingShortlistRequest ===
                                assistant.messages[index - 1]?.content.trim()
                                ? assistant.messages[index - 1]?.content
                                : undefined
                            }
                            motionEnabled={motionEnabled}
                          />
                        )}
                    </div>
                  </article>
                )
              )}
              {shortlistContext && !activeReport && (
                <AssistantShortlisting
                  key={`${assistant.conversationId}:${shortlistContext}`}
                  history={shortlistHistory}
                  initialShortlistId={shortlistContext}
                  chatRef={shortlistChat}
                  onComposerState={updateShortlistComposer}
                  motionEnabled={motionEnabled}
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
                maxLength={shortlistActive ? 300 : 2000}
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
            <div className="mt-2 flex justify-between gap-2 px-1 text-[10px] text-muted-foreground">
              <span>Enter to send · Shift + Enter for a new line</span>
              <span>
                {prompt.length}/{shortlistActive ? 300 : 2000}
              </span>
            </div>
          </form>
          <p className="mt-3 text-center text-[10px] leading-4 text-muted-foreground">
            {shortlistActive
              ? "Shortlist criteria are sent to the configured AI provider. Leave out personal details."
              : "Vimo uses the configured AI provider. Leave out personal details when describing shortlist criteria."}
          </p>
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
