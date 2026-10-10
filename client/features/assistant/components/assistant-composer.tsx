"use client"

import type { ChangeEvent, FormEvent, RefObject } from "react"
import { ArrowUp, Paperclip, Square, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupTextarea,
} from "@/components/ui/input-group"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { MAX_ATTACHMENTS, MAX_PROMPT_LENGTH, tasks } from "../data/demo-data"
import type { AssistantTask, Attachment } from "../types/assistant"

export function AssistantComposer({
  prompt,
  setPrompt,
  task,
  setTask,
  busy,
  send,
  stop,
  attachments,
  onAttach,
  onRemove,
  error,
  composer,
  fileInput,
}: {
  prompt: string
  setPrompt: (value: string) => void
  task: AssistantTask
  setTask: (value: AssistantTask) => void
  busy: boolean
  send: (event?: FormEvent<HTMLFormElement>) => void
  stop: () => void
  attachments: Attachment[]
  onAttach: (event: ChangeEvent<HTMLInputElement>) => void
  onRemove: (id: string) => void
  error: string
  composer: RefObject<HTMLTextAreaElement | null>
  fileInput: RefObject<HTMLInputElement | null>
}) {
  return (
    <form onSubmit={send} aria-label="Message the assistant" className="w-full">
      <Label htmlFor="assistant-message" className="sr-only">
        Your message
      </Label>
      <InputGroup className="rounded-2xl bg-card! opacity-100! shadow-[0_2px_12px_-6px_rgb(0_0_0/0.12)]">
        <InputGroupTextarea
          ref={composer}
          id="assistant-message"
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          placeholder="Ask Vimo to help with your programme…"
          maxLength={MAX_PROMPT_LENGTH}
          disabled={busy}
          className="min-h-24 px-4 pt-4 text-base leading-6 md:text-sm"
          aria-describedby="assistant-message-help"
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
        {attachments.length > 0 && (
          <div className="flex w-full flex-wrap gap-2 px-4 pb-2">
            {attachments.map((file) => (
              <div
                key={file.id}
                className="flex max-w-full min-w-0 items-center gap-1 rounded-md border pl-2 text-xs"
              >
                <Paperclip className="size-3 shrink-0" />
                <span className="max-w-[140px] truncate sm:max-w-[220px]">
                  {file.name}
                </span>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-xs"
                  aria-label={`Remove ${file.name}`}
                  disabled={busy}
                  onClick={() => onRemove(file.id)}
                >
                  <X />
                </Button>
              </div>
            ))}
          </div>
        )}
        <InputGroupAddon
          align="block-end"
          className="flex flex-wrap justify-between gap-2 px-3 pb-3"
        >
          <div className="flex min-w-0 items-center gap-1">
            <Input
              ref={fileInput}
              type="file"
              accept="application/pdf,image/png,image/jpeg"
              multiple
              className="hidden"
              aria-label="Attach sample files"
              disabled={busy}
              onChange={onAttach}
            />
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label="Attach files"
              title="PDF, PNG, JPG · filenames only in this preview"
              onClick={() => fileInput.current?.click()}
              disabled={busy || attachments.length >= MAX_ATTACHMENTS}
            >
              <Paperclip />
            </Button>
            <Select
              value={task}
              onValueChange={(value) => value && setTask(value)}
              items={tasks.map((item) => ({
                value: item.value,
                label: item.label,
              }))}
              disabled={busy}
            >
              <SelectTrigger
                aria-label="Assistant task"
                className="h-8! max-w-[175px] border-0 bg-transparent px-2 text-[11px] shadow-none sm:max-w-[240px]"
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {tasks.map((item) => (
                  <SelectItem key={item.value} value={item.value}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          {busy ? (
            <Button type="button" variant="outline" size="sm" onClick={stop}>
              <Square className="size-3" />
              Stop
            </Button>
          ) : (
            <Button
              type="submit"
              size="icon"
              aria-label="Send"
              disabled={!prompt.trim()}
              className="rounded-xl"
            >
              <ArrowUp />
            </Button>
          )}
        </InputGroupAddon>
      </InputGroup>
      {error && (
        <p role="alert" className="mt-2 text-xs text-destructive">
          {error}
        </p>
      )}
      <div
        id="assistant-message-help"
        className="mt-2 flex flex-wrap justify-between gap-1 px-1 text-[10px] leading-4 text-muted-foreground"
      >
        <span>Enter to send · Shift + Enter for a new line</span>
        <span>
          {prompt.length}/{MAX_PROMPT_LENGTH}
        </span>
      </div>
      {attachments.length > 0 && (
        <p className="mt-1 px-1 text-[10px] text-muted-foreground">
          Files stay on your device. Contents aren&apos;t analyzed in this
          preview.
        </p>
      )}
    </form>
  )
}
