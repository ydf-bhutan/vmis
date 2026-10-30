"use client"

import {
  useEffect,
  useRef,
  type ReactNode,
  type ChangeEvent,
  type FormEvent,
} from "react"
import {
  ArrowDownToLine,
  ArrowRight,
  Check,
  CircleHelp,
  ClipboardList,
  FileText,
  LoaderCircle,
  MessageSquarePlus,
  PanelRight,
  Paperclip,
  Pause,
  Play,
  UsersRound,
} from "lucide-react"
import { toast } from "sonner"
import { cn } from "cn"
import { PageTitle } from "@/components/page-title"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
import { Textarea } from "@/components/ui/textarea"
import { useReducedMotionPreference } from "@/hooks/use-reduced-motion-preference"
import { AssistantComposer } from "./assistant-composer"
import { AssistantContext } from "./assistant-context"
import { AssistantResponse } from "./assistant-response"
import { VimoCompanion } from "./vimo-companion"
import {
  demoEvents,
  MAX_ATTACHMENTS,
  MAX_FILE_SIZE,
  MAX_PROMPT_LENGTH,
  tasks,
} from "../data/demo-data"
import { useAssistantSession, type AssistantOutput } from "./assistant-session"
import type { AssistantResult, AssistantTask } from "../types/assistant"

const taskIcons = {
  report: FileText,
  matching: UsersRound,
  onboarding: CircleHelp,
  summary: ClipboardList,
}
const steps = [
  "Reading sample context",
  "Organizing the response",
  "Preparing your draft",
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
    task,
    setTask,
    eventId,
    setEventId,
    prompt,
    setPrompt,
    notes,
    setNotes,
    attachments,
    setAttachments,
    attachmentError,
    setAttachmentError,
    contextOpen,
    setContextOpen,
    resetOpen,
    setResetOpen,
    output,
    setOutput,
    draft,
    setDraft,
    savedDrafts,
    setSavedDrafts,
    copiedId,
    setCopiedId,
  } = useAssistantSession()
  const reducedMotion = useReducedMotionPreference()
  const composer = useRef<HTMLTextAreaElement>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const conversation = useRef<HTMLDivElement>(null)
  const event = demoEvents.find((item) => item.id === eventId) ?? demoEvents[0]

  useEffect(() => {
    const container = conversation.current
    if (container) {
      container.scrollTop = assistant.messages.length
        ? container.scrollHeight
        : 0
    }
  }, [assistant.messages.length, assistant.step])

  function send(change?: FormEvent<HTMLFormElement>) {
    change?.preventDefault()
    if (prompt.length > MAX_PROMPT_LENGTH) return
    if (assistant.send({ task, event, text: prompt, notes, attachments })) {
      setPrompt("")
      setAttachments([])
      setAttachmentError("")
    }
  }

  function chooseTask(value: AssistantTask, suggestion: string) {
    setTask(value)
    setPrompt(suggestion)
    composer.current?.focus()
  }

  function attach(change: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(change.target.files ?? [])
    change.target.value = ""
    if (!files.length) return
    const invalid = files.find(
      (file) =>
        !/\.(pdf|png|jpe?g)$/i.test(file.name) ||
        !["application/pdf", "image/png", "image/jpeg"].includes(file.type) ||
        file.size > MAX_FILE_SIZE ||
        file.size === 0
    )
    if (invalid) {
      setAttachmentError(
        "Choose non-empty PDF, PNG, or JPG files, up to 10 MB each."
      )
      return
    }
    if (attachments.length + files.length > MAX_ATTACHMENTS) {
      setAttachmentError(
        `You can attach up to ${MAX_ATTACHMENTS} files per message.`
      )
      return
    }
    setAttachments((previous) => [
      ...previous,
      ...files.map((file) => ({
        id: crypto.randomUUID(),
        name: file.name,
        size: file.size,
      })),
    ])
    setAttachmentError("")
  }

  function openOutput(
    id: string,
    result: AssistantResult,
    kind: AssistantOutput["kind"]
  ) {
    if (kind === "draft") setDraft(savedDrafts[id] ?? result.report ?? "")
    setOutput({ id, result, kind })
  }

  async function copy(id: string, result: AssistantResult) {
    try {
      await navigator.clipboard.writeText(
        `DEMO RESPONSE — Sample VMIS data\n\n${result.title}\n${result.description}\n\n${result.points.join("\n\n")}`
      )
      setCopiedId(id)
      toast.success("Sample response copied")
    } catch {
      toast.error(
        "Copy is unavailable. Select the response text to copy it manually."
      )
    }
  }

  function downloadDraft() {
    const url = URL.createObjectURL(
      new Blob([`VMIS FRONTEND DEMO — Not an official report\n\n${draft}`], {
        type: "text/plain;charset=utf-8",
      })
    )
    const link = document.createElement("a")
    link.href = url
    link.download = "vmis-demo-report.txt"
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 0)
  }

  function reset() {
    assistant.reset()
    setPrompt("")
    setAttachments([])
    setAttachmentError("")
    setSavedDrafts({})
    setDraft("")
    setNotes("")
    setOutput(null)
    setResetOpen(false)
    setCopiedId(null)
    composer.current?.focus()
  }

  const contextProps = {
    event,
    notes,
    onEventChange: setEventId,
    onNotesChange: setNotes,
    disabled: assistant.busy,
  }

  return (
    <section
      aria-label="Vimo workspace"
      className="flex min-h-0 min-w-0 flex-1 flex-col"
    >
      <div
        className={cn(
          "flex min-h-16 shrink-0 items-center justify-between gap-2 border-b bg-card/70",
          compact ? "px-3" : "px-4 sm:px-7"
        )}
      >
        <div className="flex min-w-0 items-center gap-2.5">
          {!compact && (
            <VimoCompanion
              motionEnabled={motionEnabled}
              compact
              interactive={false}
            />
          )}
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              {compact ? (
                <h2 className="text-lg font-semibold tracking-tight">Vimo</h2>
              ) : (
                <PageTitle>Vimo</PageTitle>
              )}
              <Badge
                variant="outline"
                className="h-4 text-[9px] font-normal text-muted-foreground"
                title="Frontend preview with sample data and scripted replies"
              >
                Demo
              </Badge>
            </div>
            <p className="text-[11px] text-muted-foreground">
              Your VMIS assistant
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={
              motionEnabled
                ? "Pause companion animation"
                : "Enable companion animation"
            }
            title={
              reducedMotion
                ? "Your device prefers reduced motion"
                : motionEnabled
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
            aria-label="Context"
            onClick={() => setContextOpen(true)}
          >
            <PanelRight className="size-4" />
            <span className={compact ? "sr-only" : "hidden sm:inline"}>
              Context
            </span>
          </Button>
          <Button
            variant="ghost"
            size={compact ? "icon-sm" : "sm"}
            aria-label="New conversation"
            onClick={() =>
              assistant.messages.length ||
              prompt.trim() ||
              notes.trim() ||
              attachments.length ||
              Object.keys(savedDrafts).length
                ? setResetOpen(true)
                : reset()
            }
          >
            <MessageSquarePlus className="size-4" />
            <span className={compact ? "sr-only" : "hidden sm:inline"}>
              New conversation
            </span>
          </Button>
          {actions}
        </div>
      </div>

      <div
        ref={conversation}
        role="log"
        aria-label="Assistant conversation"
        aria-live="polite"
        aria-relevant="additions"
        aria-busy={assistant.busy}
        className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 sm:px-7"
      >
        {!assistant.messages.length ? (
          <div className="mx-auto flex min-h-full max-w-[720px] flex-col items-center justify-center py-6 text-center">
            <VimoCompanion motionEnabled={motionEnabled} compact={compact} />
            <p className="mt-1 hidden text-xs font-medium text-muted-foreground sm:block">
              Hi, I’m Vimo.
            </p>
            <h2
              className={cn(
                "mt-2 font-medium tracking-tight",
                compact ? "text-2xl" : "text-[26px] sm:text-[34px]"
              )}
            >
              How can I help today?
            </h2>
            <p className="mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
              Reports, answers, and next steps for your programme.
            </p>
            <div className="mt-5 grid w-full max-w-[620px] grid-cols-2 gap-2 text-left sm:mt-7 sm:gap-3">
              {tasks.map((item) => {
                const Icon = taskIcons[item.value]
                return (
                  <Button
                    key={item.value}
                    variant="outline"
                    className="group h-auto min-w-0 items-center justify-start gap-2.5 border-border/70 bg-card/50 px-3 py-3.5 text-left whitespace-normal hover:border-primary/30 hover:bg-card sm:px-4"
                    onClick={() => chooseTask(item.value, item.prompt)}
                  >
                    <Icon className="size-4 shrink-0 text-muted-foreground" />
                    <span className="min-w-0 flex-1 text-[11px] leading-5 font-normal sm:text-xs">
                      {item.label}
                    </span>
                    <ArrowRight className="hidden size-3 text-muted-foreground/60 sm:block" />
                  </Button>
                )
              })}
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-[760px] space-y-8 py-8">
            {assistant.messages.map((message) =>
              message.role === "user" ? (
                <article
                  key={message.id}
                  aria-label="Your message"
                  className="ml-auto max-w-[90%] sm:max-w-[80%]"
                >
                  <div className="rounded-2xl rounded-tr-md bg-muted/70 px-4 py-3 text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
                    {message.text}
                  </div>
                  {message.attachments.length > 0 && (
                    <ul className="mt-2 flex flex-wrap justify-end gap-2">
                      {message.attachments.map((file) => (
                        <li
                          key={file.id}
                          className="flex max-w-full min-w-0 items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] text-muted-foreground"
                        >
                          <Paperclip className="size-3 shrink-0" />
                          <span className="truncate">{file.name}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </article>
              ) : (
                <AssistantResponse
                  key={message.id}
                  result={message.result}
                  onDraft={() =>
                    openOutput(message.id, message.result, "draft")
                  }
                  onSources={() =>
                    openOutput(message.id, message.result, "sources")
                  }
                  onCopy={() => void copy(message.id, message.result)}
                  copied={copiedId === message.id}
                  motionEnabled={motionEnabled}
                />
              )
            )}
            {assistant.busy && (
              <div role="status" className="flex items-start gap-3">
                <VimoCompanion
                  motionEnabled={motionEnabled}
                  state="working"
                  compact
                />
                <div className="space-y-2 pt-1">
                  <p className="flex items-center gap-2 text-xs font-medium">
                    <LoaderCircle className="size-3 animate-spin motion-reduce:animate-none" />
                    Vimo is preparing a sample response
                  </p>
                  {steps.map((text, index) => (
                    <p
                      key={text}
                      className={cn(
                        "flex items-center gap-2 text-[11px]",
                        index <= assistant.step!
                          ? "text-muted-foreground"
                          : "text-muted-foreground/40"
                      )}
                    >
                      <Check
                        className={cn(
                          "size-3",
                          index < assistant.step!
                            ? "text-primary-text"
                            : "opacity-0"
                        )}
                      />
                      {text}
                    </p>
                  ))}
                </div>
              </div>
            )}
            {assistant.notice && (
              <div role="status" className="flex items-center gap-3">
                {assistant.notice.startsWith("Response stopped") && (
                  <VimoCompanion
                    motionEnabled={motionEnabled}
                    state="dismissed"
                    compact
                  />
                )}
                <p className="text-xs text-muted-foreground">
                  {assistant.notice}
                </p>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="mx-auto w-full max-w-[816px] shrink-0 px-4 pt-3 pb-4 sm:px-7">
        <div className="mb-2 flex min-w-0 items-center justify-between gap-2 px-1">
          <Button
            variant="ghost"
            size="xs"
            onClick={() => setContextOpen(true)}
            className="h-auto max-w-full justify-start gap-1.5 px-0 text-[10px] font-normal text-muted-foreground"
          >
            <span className="size-1 rounded-full bg-primary-text" />
            <span className="truncate">
              {task === "onboarding" ? "General guidance" : event.title}
            </span>
            <span className="shrink-0 text-muted-foreground/60">· Sample</span>
          </Button>
          <span className="shrink-0 text-[10px] text-muted-foreground">
            {task === "onboarding" ? "Guidance" : "Event context"}
          </span>
        </div>
        <AssistantComposer
          prompt={prompt}
          setPrompt={setPrompt}
          task={task}
          setTask={setTask}
          busy={assistant.busy}
          send={send}
          stop={assistant.stop}
          attachments={attachments}
          onAttach={attach}
          onRemove={(id) =>
            setAttachments((previous) =>
              previous.filter((item) => item.id !== id)
            )
          }
          error={attachmentError}
          composer={composer}
          fileInput={fileInput}
        />
        <p className="mt-3 text-center text-[10px] leading-4 text-muted-foreground">
          Demo with sample replies. No changes are made to VMIS.
        </p>
      </div>

      <Sheet open={contextOpen} onOpenChange={setContextOpen}>
        <SheetContent className="w-full! gap-0 overflow-y-auto sm:max-w-md!">
          <SheetHeader className="border-b p-5">
            <SheetTitle>Task context</SheetTitle>
            <SheetDescription>
              Choose the sample event and details for your next message.
            </SheetDescription>
          </SheetHeader>
          <div className="p-5">
            <AssistantContext {...contextProps} />
          </div>
        </SheetContent>
      </Sheet>
      <Sheet
        open={output !== null}
        onOpenChange={(open) => !open && setOutput(null)}
      >
        <SheetContent className="w-full! gap-0 overflow-y-auto sm:max-w-2xl!">
          <SheetHeader className="border-b p-5">
            <SheetTitle>
              {output?.kind === "draft"
                ? "Review your demo draft"
                : "Example sources"}
            </SheetTitle>
            <SheetDescription>
              {output?.kind === "draft"
                ? "Edit this sample report. Choose Keep draft before closing; drafts disappear on reload."
                : "Fictional source records used by this sample response."}
            </SheetDescription>
          </SheetHeader>
          {output && (
            <div className="space-y-5 p-5">
              <Badge variant="outline">
                {output.result.task === "onboarding"
                  ? "General guidance"
                  : output.result.event.title}{" "}
                · Demo
              </Badge>
              {output.kind === "draft" ? (
                <>
                  <div className="space-y-2">
                    <Label htmlFor="assistant-report-draft">Report draft</Label>
                    <Textarea
                      id="assistant-report-draft"
                      value={draft}
                      maxLength={12000}
                      onChange={(change) => setDraft(change.target.value)}
                      className="text-sm leading-6"
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      disabled={!draft.trim()}
                      onClick={() => {
                        setSavedDrafts((previous) => ({
                          ...previous,
                          [output.id]: draft,
                        }))
                        toast.success("Demo draft kept in this conversation")
                        setOutput(null)
                      }}
                    >
                      <Check />
                      Keep draft in session
                    </Button>
                    <Button
                      variant="outline"
                      disabled={!draft.trim()}
                      onClick={downloadDraft}
                    >
                      <ArrowDownToLine />
                      Download demo draft
                    </Button>
                  </div>
                  <p className="text-xs leading-5 text-muted-foreground">
                    This saves no official report and credits no service hours.
                  </p>
                </>
              ) : (
                <div className="space-y-3">
                  {output.result.sources.map((source, index) => (
                    <Card
                      key={source.title}
                      className="gap-2 rounded-lg px-4 py-4 shadow-none ring-border"
                    >
                      <p className="text-[10px] font-medium text-muted-foreground">
                        Source {index + 1} · Sample
                      </p>
                      <h3 className="text-sm font-semibold">{source.title}</h3>
                      <p className="text-sm leading-6 break-words text-muted-foreground">
                        {source.detail}
                      </p>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          )}
        </SheetContent>
      </Sheet>
      <AlertDialog open={resetOpen} onOpenChange={setResetOpen}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Start a new conversation?</AlertDialogTitle>
            <AlertDialogDescription>
              This clears your messages, attachments, notes, and session drafts.
              Download any draft you want to keep first.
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
    </section>
  )
}
