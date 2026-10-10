"use client"

import Image, { type StaticImageData } from "next/image"
import { useEffect, useRef, useState } from "react"
import { cn } from "cn"
import greetingAnimation from "@/assets/ai-agent/vimo-greeting.gif"
import idleAnimation from "@/assets/ai-agent/vimo-idle.gif"
import workingAnimation from "@/assets/ai-agent/vimo-working.gif"
import dismissedAnimation from "@/assets/ai-agent/vimo-stopped.gif"
import poster from "@/assets/ai-agent/vimo-idle-poster.svg"
import { Button } from "@/components/ui/button"
import { useReducedMotionPreference } from "@/hooks/use-reduced-motion-preference"

type CompanionState = "idle" | "greeting" | "working" | "complete" | "dismissed"

const animations = {
  idle: { image: idleAnimation, duration: null },
  greeting: { image: greetingAnimation, duration: 4000 },
  working: { image: workingAnimation, duration: null },
  complete: { image: idleAnimation, duration: null },
  dismissed: { image: dismissedAnimation, duration: 5000 },
} satisfies Record<
  CompanionState,
  { image: StaticImageData; duration: number | null }
>

export function VimoAvatar({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "flex size-8 shrink-0 items-center justify-center",
        className
      )}
    >
      <Image
        src={poster}
        alt=""
        width={250}
        height={250}
        unoptimized
        className="size-[78.125%] object-contain"
      />
    </span>
  )
}

export function VimoCompanion({
  motionEnabled,
  state = "idle",
  compact = false,
  interactive = true,
}: {
  motionEnabled: boolean
  state?: CompanionState
  compact?: boolean
  interactive?: boolean
}) {
  const reducedMotion = useReducedMotionPreference()
  const [settled, setSettled] = useState(false)
  const [reaction, setReaction] = useState<"idle" | "greeting" | null>(null)
  const reactionTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const canAnimate = motionEnabled && reducedMotion === false

  useEffect(() => {
    const duration = animations[state].duration
    if (duration === null) return
    const timer = setTimeout(() => setSettled(true), duration)
    return () => clearTimeout(timer)
  }, [state])

  useEffect(
    () => () => {
      if (reactionTimer.current) clearTimeout(reactionTimer.current)
    },
    []
  )

  function react(kind: "idle" | "greeting") {
    if (!canAnimate) return
    if (reactionTimer.current) clearTimeout(reactionTimer.current)
    setReaction(kind)
    reactionTimer.current = setTimeout(() => setReaction(null), 4000)
  }

  const currentState =
    reaction ??
    (settled && animations[state].duration !== null ? "idle" : state)
  const animated = canAnimate
  const className = cn(
    "flex shrink-0 items-center justify-center",
    compact ? "size-9" : "size-16 sm:size-32"
  )
  const artwork = (
    <Image
      src={animated ? animations[currentState].image : poster}
      alt={
        state === "idle" && interactive
          ? "Vimo, your orange VMIS companion"
          : ""
      }
      width={320}
      height={320}
      unoptimized
      // Match the SVG's 250px canvas to the GIFs' 320px canvas to avoid a size jump.
      className={cn(
        "object-contain",
        animated ? "size-full" : "size-[78.125%]"
      )}
    />
  )

  if (state !== "idle" || !interactive) {
    return (
      <div
        data-companion-state={state}
        data-motion={animated ? "playing" : "still"}
        aria-hidden="true"
        className={className}
      >
        {artwork}
      </div>
    )
  }

  return (
    <Button
      type="button"
      variant="ghost"
      aria-label="Say hello to Vimo"
      data-companion-state={currentState}
      data-motion={animated ? "playing" : "still"}
      className={cn(className, "rounded-full p-0 hover:bg-transparent")}
      onPointerEnter={() => react("idle")}
      onClick={() => react("greeting")}
    >
      {artwork}
    </Button>
  )
}
