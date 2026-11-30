"use client"
import Image from "next/image"
import { useEffect, useState } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { userInitials } from "@/features/users/lib/user-identity"
import { portraitUrl } from "../api/directory-api"
import type { PublicCoordinator } from "../types"

type CoordinatorCardProps = {
  person: PublicCoordinator
  privatePreview?: boolean
  localPortrait?: string
}

export function CoordinatorCard(props: CoordinatorCardProps) {
  return (
    <CoordinatorCardContent
      key={JSON.stringify([
        props.person.portrait_url,
        props.privatePreview,
        props.localPortrait,
      ])}
      {...props}
    />
  )
}

function CoordinatorCardContent({
  person,
  privatePreview = false,
  localPortrait,
}: CoordinatorCardProps) {
  const [portrait, setPortrait] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    if (!person.portrait_url || localPortrait) return () => controller.abort()
    portraitUrl(person.portrait_url, privatePreview, controller.signal)
      .then((url) => {
        if (!controller.signal.aborted) setPortrait(url)
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true)
      })
    return () => controller.abort()
  }, [person.portrait_url, privatePreview, localPortrait])
  const image = localPortrait || portrait
  return (
    <article aria-labelledby={`coordinator-${person.id}`} className="h-full">
      <Card className="h-full gap-0 overflow-hidden rounded-2xl border border-[#e8e0d6] bg-white py-0 text-[#29231d] shadow-none ring-0">
        <div className="relative aspect-[4/3] w-full overflow-hidden bg-[#f5eee5]">
          {image && !failed ? (
            <Image
              src={image}
              alt={`Portrait of ${person.name}`}
              fill
              unoptimized
              sizes="(max-width: 768px) 100vw, (max-width: 1024px) 50vw, 33vw"
              className="object-cover object-center"
              referrerPolicy="no-referrer"
              onError={() => setFailed(true)}
            />
          ) : (
            <div className="grid h-full place-items-center">
              <Avatar className="size-20">
                <AvatarFallback className="bg-card text-2xl text-muted-foreground">
                  {userInitials(person.name)}
                </AvatarFallback>
              </Avatar>
            </div>
          )}
        </div>
        <CardContent className="flex flex-1 flex-col p-5">
          <h3
            id={`coordinator-${person.id}`}
            className="text-lg font-semibold [overflow-wrap:anywhere] break-words"
          >
            {person.name}
          </h3>
          <div className="mt-2">
            {person.assignments.slice(0, 1).map((assignment, index) => (
              <div key={`${assignment.kind}-${index}`}>
                <span className="inline-block max-w-full rounded-full border border-[#e8e0d6] px-2.5 py-0.5 text-xs [overflow-wrap:anywhere]">
                  {assignment.role}
                </span>
                <p className="mt-1 text-sm [overflow-wrap:anywhere] break-words text-[#625950]">
                  {[assignment.organization, assignment.dzongkhag]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              </div>
            ))}
          </div>
          <p className="mt-3 text-sm leading-6 [overflow-wrap:anywhere] break-words whitespace-pre-line">
            {person.introduction}
          </p>
          {person.quote && (
            <blockquote className="mt-3 border-t border-[#e8e0d6] pt-2 text-sm leading-6 [overflow-wrap:anywhere] break-words whitespace-pre-line text-[#625950]">
              “{person.quote}”
            </blockquote>
          )}
        </CardContent>
      </Card>
    </article>
  )
}
