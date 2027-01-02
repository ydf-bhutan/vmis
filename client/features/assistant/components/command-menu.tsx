import { useEffect, useRef } from "react"
import { cn } from "cn"
import {
  Command,
  CommandGroup,
  CommandItem,
  CommandList,
} from "@/components/ui/command"
import type { SlashCommand } from "../lib/commands"

const groups = ["Chat", "Ask Vimo"]

/** Slash commands beside the composer, which keeps focus and handles the keys. */
export function CommandMenu({
  id,
  commands,
  selected,
  side = "top",
  onHighlight,
  onActiveOption,
  onRun,
}: {
  id: string
  commands: SlashCommand[]
  selected: string
  side?: "top" | "bottom"
  onHighlight: (name: string) => void
  // The highlighted option's element ID, for the composer's screen reader link.
  onActiveOption: (id: string | undefined) => void
  onRun: (command: SlashCommand) => void
}) {
  const menu = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const option = menu.current?.querySelector(`[data-value="${selected}"]`)
    onActiveOption(option?.id)
    option?.scrollIntoView?.({ block: "nearest" })
  }, [selected, onActiveOption])
  return (
    <div
      ref={menu}
      id={id}
      className={cn(
        "absolute inset-x-0 z-20 rounded-xl shadow-md ring-1 ring-foreground/10",
        side === "top" ? "bottom-full mb-2" : "top-full mt-2"
      )}
      // Keep focus in the composer while an item is clicked.
      onMouseDown={(event) => event.preventDefault()}
    >
      <Command
        label="Vimo commands"
        shouldFilter={false}
        value={selected}
        onValueChange={onHighlight}
      >
        <CommandList
          label="Vimo commands"
          className={cn(side === "bottom" && "max-h-52")}
        >
          {groups.map((group) => {
            const items = commands.filter(
              (item) => (item.question ? "Ask Vimo" : "Chat") === group
            )
            return items.length ? (
              <CommandGroup key={group} heading={group}>
                {items.map((command) => (
                  <CommandItem
                    key={command.name}
                    value={command.name}
                    disabled={command.disabled}
                    onSelect={() => onRun(command)}
                  >
                    <command.icon aria-hidden="true" />
                    <span className="flex min-w-0 flex-wrap gap-x-2">
                      <span className="font-medium">/{command.name}</span>
                      <span className="text-muted-foreground">
                        {command.description}
                      </span>
                    </span>
                  </CommandItem>
                ))}
              </CommandGroup>
            ) : null
          })}
        </CommandList>
      </Command>
    </div>
  )
}
