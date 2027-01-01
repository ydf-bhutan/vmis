import type { LucideIcon } from "lucide-react"

export type SlashCommand = {
  name: string
  description: string
  icon: LucideIcon
  // Sent to Vimo as written; commands without one act on the chat itself.
  question?: string
  disabled?: boolean
}

/** Commands to list while the message is only a slash and part of a name. */
export function matchCommands(commands: SlashCommand[], text: string) {
  const typed = /^\/([a-z]*)$/i.exec(text)?.[1].toLowerCase()
  return typed === undefined
    ? []
    : commands.filter((command) => command.name.startsWith(typed))
}
