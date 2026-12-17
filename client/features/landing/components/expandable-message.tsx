"use client"

import { useId, useRef, useState, type ReactNode } from "react"
import { cn } from "cn"
import { ChevronDown } from "lucide-react"
import { Button } from "@/components/ui/button"

/**
 * Shows the opening of a long message on phones and tablets, with a control
 * to read the rest. Wide screens always show the whole message.
 */
export function ExpandableMessage({ children }: { children: ReactNode }) {
  const [expanded, setExpanded] = useState(false)
  const contentId = useId()
  const rootRef = useRef<HTMLDivElement>(null)

  return (
    <div ref={rootRef} className="scroll-mt-24">
      <div
        id={contentId}
        className={cn(
          "space-y-5",
          !expanded &&
            "max-lg:max-h-[17rem] max-lg:overflow-hidden max-lg:mask-[linear-gradient(to_bottom,black_55%,transparent)]"
        )}
      >
        {children}
      </div>
      <Button
        type="button"
        variant="outline"
        className="mt-4 bg-transparent lg:hidden"
        aria-controls={contentId}
        aria-expanded={expanded}
        onClick={() => {
          if (expanded) {
            rootRef.current?.scrollIntoView({ block: "nearest" })
          }
          setExpanded(!expanded)
        }}
      >
        {expanded ? "Show less" : "Read the full message"}
        <ChevronDown
          aria-hidden="true"
          className={cn("size-3.5", expanded && "rotate-180")}
        />
      </Button>
    </div>
  )
}
