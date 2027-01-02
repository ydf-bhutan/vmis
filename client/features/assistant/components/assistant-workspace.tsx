"use client"

import {
  useCallback,
  useEffect,
  useId,
  Fragment,
  useLayoutEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react"
import {
  ArrowDown,
  ArrowUp,
  Check,
  Copy,
  Eraser,
  FoldVertical,
  History,
  MessageSquarePlus,
  Square,
  Slash,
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
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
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
import { matchCommands, type SlashCommand } from "../lib/commands"
import { questionCommands, suggestionsFor } from "../lib/suggestions"
import { useAssistantSession } from "./assistant-session"
import { ReplyText } from "./reply-text"
import { ActionCard } from "./action-card"
import { VIMO_INTRODUCTION } from "./assistant-pending"
import { SuggestionCards } from "./suggestion-cards"
import { ContextDivider } from "./context-divider"
import { VimoIcon } from "./vimo-icon"
import { VimoReply, VimoActivity } from "./vimo-reply"
import { ConversationHistory } from "./conversation-history"
import { CommandMenu } from "./command-menu"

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
  const [composerFocused, setComposerFocused] = useState(false)
  const [dismissedMenu, setDismissedMenu] = useState("")
  const [highlighted, setHighlighted] = useState("")
  const [activeOption, setActiveOption] = useState<string>()
  const [awayFromLatest, setAwayFromLatest] = useState(false)
  const menuId = useId()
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

  const followLatest = useCallback(() => {
    const element = conversation.current
    if (element && followResponse.current)
      element.scrollTop = element.scrollHeight
  }, [])

  useEffect(followLatest, [
    followLatest,
    assistant.messages.length,
    lastContent,
    assistant.contextMarks,
  ])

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
    const command = commands.find(({ name }) => prompt.trim() === `/${name}`)
    if (command) runCommand(command)
    else if (submit(prompt)) setPrompt("")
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
  // An empty chat centers the composer above suggestions; a chat docks it below.
  const welcome =
    !assistant.messages.length && !assistant.loading && !assistant.loadError
  const conversationBusy = assistant.busy || assistant.updatingContext
  const lastReply = assistant.messages.findLast(
    (message) =>
      message.role === "assistant" &&
      message.status === "complete" &&
      message.content
  )
  const canUpdateContext =
    assistant.saved &&
    !conversationBusy &&
    !composerBlocked &&
    assistant.messages.length > 0
  const commands: SlashCommand[] = [
    {
      name: "new",
      description: "Start a new chat",
      icon: MessageSquarePlus,
      disabled: conversationBusy,
    },
    {
      name: "compact",
      description: "Summarize older messages to shorten what Vimo rereads",
      icon: FoldVertical,
      disabled: !canUpdateContext,
    },
    {
      name: "clear",
      description: "Make Vimo forget the messages above, but keep them here",
      icon: Eraser,
      disabled: !canUpdateContext,
    },
    { name: "history", description: "Open your earlier chats", icon: History },
    {
      name: "copy",
      description: "Copy Vimo's last reply",
      icon: Copy,
      disabled: !lastReply,
    },
    ...questionCommands(can).map((command) => ({
      ...command,
      disabled: conversationBusy || composerBlocked,
    })),
  ]
  const matches =
    composerFocused && !composerBlocked && prompt !== dismissedMenu
      ? matchCommands(commands, prompt)
      : []
  const menuOpen = matches.length > 0
  const enabledMatches = matches.filter((command) => !command.disabled)
  const selected =
    enabledMatches.find((command) => command.name === highlighted) ??
    enabledMatches[0]

  function runCommand(command: SlashCommand) {
    if (command.disabled) {
      toast.info(`/${command.name} is not available right now.`)
      return
    }
    setPrompt("")
    setHighlighted("")
    if (command.question) {
      submit(command.question)
      return
    }
    switch (command.name) {
      case "new":
        reset()
        break
      case "compact":
        followResponse.current = true
        assistant.compactContext()
        break
      case "clear":
        followResponse.current = true
        assistant.clearContext()
        break
      case "history":
        setHistoryOpen(true)
        break
      case "copy":
        if (lastReply) void copy(lastReply.id, lastReply.content)
    }
  }

  function onComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.nativeEvent.isComposing) return
    if (menuOpen) {
      if (event.key === "Escape") {
        event.preventDefault()
        event.stopPropagation()
        setDismissedMenu(prompt)
        return
      }
      if (selected && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
        event.preventDefault()
        const step = event.key === "ArrowDown" ? 1 : -1
        const index = enabledMatches.indexOf(selected) + step
        setHighlighted(enabledMatches.at(index % enabledMatches.length)!.name)
        return
      }
      if (selected && event.key === "Tab" && !event.shiftKey) {
        event.preventDefault()
        setPrompt(`/${selected.name}`)
        return
      }
      if (selected && event.key === "Enter" && !event.shiftKey) {
        event.preventDefault()
        runCommand(selected)
        return
      }
    }
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault()
      send()
    }
  }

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
          className={cn(
            "flex min-h-0 flex-1 flex-col",
            // Unequal space keeps the greeting a little above the middle.
            welcome &&
              "[scrollbar-width:none] overflow-y-auto overscroll-contain before:flex-[2] after:flex-[3] [&::-webkit-scrollbar]:hidden"
          )}
        >
          <div
            ref={conversation}
            onScroll={(event) => {
              const element = event.currentTarget
              const atLatest =
                element.scrollHeight -
                  element.scrollTop -
                  element.clientHeight <
                100
              followResponse.current = atLatest
              setAwayFromLatest(!atLatest)
            }}
            role="log"
            aria-label="Assistant conversation"
            aria-live="polite"
            aria-relevant="additions"
            aria-busy={assistant.busy || assistant.loading}
            className={cn(
              "px-4 sm:px-7",
              welcome
                ? "shrink-0"
                : "min-h-0 flex-1 [scrollbar-width:none] overflow-y-auto overscroll-contain [&::-webkit-scrollbar]:hidden"
            )}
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
              <div className="mx-auto flex max-w-[720px] flex-col items-center pt-6 pb-4 text-center">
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
                    : VIMO_INTRODUCTION}
                </p>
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
                    <Fragment key={message.id}>
                      <VimoReply
                        startedAt={
                          message.status === "streaming" &&
                          message.content.trim()
                            ? message.startedAt
                            : undefined
                        }
                        durationMs={message.durationMs}
                      >
                        <ReplyText
                          content={message.content}
                          live={message.status === "streaming"}
                          onGrow={followLatest}
                        >
                          {message.status === "complete" && message.content && (
                            <Button
                              variant="ghost"
                              size="icon-sm"
                              className="mt-2"
                              aria-label="Copy assistant response"
                              onClick={() =>
                                void copy(message.id, message.content)
                              }
                            >
                              {copiedId === message.id ? <Check /> : <Copy />}
                            </Button>
                          )}
                        </ReplyText>
                        {message.status === "streaming" &&
                          (!message.content.trim() || message.steps) && (
                            <VimoActivity
                              steps={message.steps}
                              composing={message.composing}
                              startedAt={
                                message.content.trim()
                                  ? undefined
                                  : message.startedAt
                              }
                            />
                          )}
                        {message.actions?.map((action) => (
                          <ActionCard
                            key={action.id}
                            action={action}
                            onChange={assistant.updateAction}
                          />
                        ))}
                      </VimoReply>
                      {assistant.contextMarks
                        .filter((mark) => mark.after === message.id)
                        .map((mark) => (
                          <ContextDivider key={mark.after} mark={mark} />
                        ))}
                    </Fragment>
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
                className="absolute -top-8 left-1/2 -translate-x-1/2 bg-card shadow-sm dark:bg-card dark:hover:bg-muted"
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
              <div className="mb-2 flex flex-wrap items-center justify-between gap-x-2 rounded-xl border px-3 py-1.5 text-sm">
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
            <form
              onSubmit={send}
              aria-label="Message the assistant"
              className="relative"
            >
              {menuOpen && (
                <CommandMenu
                  id={menuId}
                  commands={matches}
                  selected={selected?.name ?? ""}
                  side={welcome ? "bottom" : "top"}
                  onHighlight={setHighlighted}
                  onActiveOption={setActiveOption}
                  onRun={runCommand}
                />
              )}
              <Label htmlFor="assistant-message" className="sr-only">
                Your message
              </Label>
              <InputGroup
                className={cn(
                  "bg-card! opacity-100! has-[[data-slot=input-group-control]:focus-visible]:ring-ring/15",
                  welcome
                    ? "flex-wrap justify-between rounded-2xl"
                    : "items-end rounded-xl"
                )}
              >
                <InputGroupAddon
                  className={cn("py-1.5 pl-3", welcome && "order-none pb-2.5")}
                >
                  <Tooltip>
                    <TooltipTrigger
                      render={
                        <Button
                          type="button"
                          variant="outline"
                          size="icon"
                          aria-label="Show commands"
                          disabled={composerBlocked || Boolean(prompt.trim())}
                          onClick={() => {
                            setDismissedMenu("")
                            setPrompt("/")
                            composer.current?.focus()
                          }}
                        />
                      }
                    >
                      <Slash aria-hidden="true" />
                    </TooltipTrigger>
                    <TooltipContent>Commands (type /)</TooltipContent>
                  </Tooltip>
                </InputGroupAddon>
                <InputGroupTextarea
                  ref={composer}
                  id="assistant-message"
                  value={prompt}
                  onChange={(event) => {
                    setPrompt(event.target.value)
                    setDismissedMenu("")
                    setHighlighted("")
                  }}
                  onFocus={() => setComposerFocused(true)}
                  onBlur={() => setComposerFocused(false)}
                  aria-autocomplete="list"
                  aria-controls={menuOpen ? menuId : undefined}
                  aria-activedescendant={menuOpen ? activeOption : undefined}
                  placeholder="Ask Vimo, or type / for commands"
                  maxLength={2000}
                  // Stay focusable while a chat on screen refreshes; sending waits.
                  disabled={
                    assistant.loadError ||
                    (assistant.loading && !assistant.messages.length)
                  }
                  rows={1}
                  className={cn(
                    "max-h-48 text-base leading-6 md:text-sm",
                    welcome
                      ? "order-first min-h-20 basis-full px-4 pt-4"
                      : "min-h-0 px-2 py-2.5"
                  )}
                  onKeyDown={onComposerKeyDown}
                />
                <InputGroupAddon
                  align="inline-end"
                  className={cn("py-1.5 pr-3", welcome && "pb-2.5")}
                >
                  {conversationBusy ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="icon"
                      aria-label="Stop"
                      title="Stop"
                      onClick={assistant.stop}
                    >
                      <Square />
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
          {welcome && !activeReport && suggestions.length > 0 && (
            <div className="mx-auto w-full max-w-[816px] shrink-0 px-4 pb-6 sm:px-7">
              <SuggestionCards
                suggestions={suggestions}
                disabled={composerBlocked}
                onSelect={submit}
              />
            </div>
          )}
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
