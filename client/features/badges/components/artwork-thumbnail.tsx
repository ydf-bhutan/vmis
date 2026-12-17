"use client"

import { Trophy } from "lucide-react"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { cn } from "@/lib/utils"

export function ArtworkThumbnail({
  src,
  alt = "",
  className,
}: {
  src?: string
  alt?: string
  className?: string
}) {
  return (
    <Avatar
      className={cn(
        "size-9 rounded-lg bg-muted/50 after:rounded-lg",
        className
      )}
    >
      <AvatarImage
        src={src}
        alt={alt}
        referrerPolicy="no-referrer"
        className="rounded-lg object-contain p-1"
      />
      <AvatarFallback className="rounded-lg bg-transparent">
        <Trophy aria-hidden="true" className="size-1/2" />
      </AvatarFallback>
    </Avatar>
  )
}
