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
import { NameChangeProposal } from "./name-proposal"
import { VimoCompanion } from "./vimo-companion"
import { ConversationHistory } from "./conversation-history"

const suggestions = [
  "Help me plan a volunteering activity.",
  "How can I write a clear event report?",
  "Explain volunteer onboarding.",
  "Suggest ways to engage volunteers.",
]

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
  } = useAssistantSession()
  const reducedMotion = useReducedMotionPreference()
  const [historyOpen, setHistoryOpen] = useState(false)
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

  function send(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault()
    if (assistant.send(prompt)) {
      followResponse.current = true
      setPrompt("")
    }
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
                Ask a question or explore an idea together.
              </p>
              <div className="mt-6 grid w-full max-w-[620px] grid-cols-2 gap-2 text-left sm:gap-3">
                {suggestions.map((suggestion) => (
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
                  <article
                    key={message.id}
                    aria-label="Your message"
                    className="ml-auto max-w-[90%] sm:max-w-[80%]"
                  >
                    <div className="rounded-2xl rounded-tr-md bg-muted/70 px-4 py-3 text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
                      {message.content}
                    </div>
                  </article>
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
                      {message.proposal && message.status === "complete" && (
                        <NameChangeProposal
                          proposal={message.proposal}
                          status={message.proposalStatus}
                          onDecision={(status) =>
                            assistant.recordProposalDecision(message.id, status)
                          }
                        />
                      )}
                    </div>
                  </article>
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
        <div className="mx-auto w-full max-w-[816px] shrink-0 px-4 pt-3 pb-4 sm:px-7">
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
                disabled={assistant.busy || composerBlocked}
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
            <div className="mt-2 flex justify-between gap-2 px-1 text-[10px] text-muted-foreground">
              <span>Enter to send · Shift + Enter for a new line</span>
              <span>{prompt.length}/2000</span>
            </div>
          </form>
          <p className="mt-3 text-center text-[10px] leading-4 text-muted-foreground">
            Messages are saved in your chat history. Messages and permitted user
            search results are sent to the configured AI provider.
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
