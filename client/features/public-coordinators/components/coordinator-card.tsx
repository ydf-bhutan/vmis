"use client"
import Image from "next/image"
import { useEffect, useState } from "react"
import { Card, CardContent } from "@/components/ui/card"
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
              onError={() => setFailed(true)}
            />
          ) : (
            <p className="grid h-full place-items-center text-sm text-[#625950]">
              {failed ? "Portrait unavailable" : "Portrait preview"}
            </p>
          )}
        </div>
        <CardContent className="flex flex-1 flex-col px-5 pt-5 pb-6">
          <h3 id={`coordinator-${person.id}`} className="text-lg font-semibold">
            {person.name}
          </h3>
          <div className="mt-2 space-y-3">
            {person.assignments.map((assignment, index) => (
              <div key={`${assignment.kind}-${index}`}>
                <span className="inline-block rounded-full border border-[#e8e0d6] px-2.5 py-0.5 text-xs">
                  {assignment.role}
                </span>
                <p className="mt-2 text-sm text-[#625950]">
                  {[assignment.organization, assignment.dzongkhag]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              </div>
            ))}
          </div>
          <p className="mt-4 text-sm leading-6 whitespace-pre-line">
            {person.introduction}
          </p>
          {person.quote && (
            <blockquote className="mt-6 border-t border-[#e8e0d6] pt-5 text-sm leading-6">
              <span
                aria-hidden="true"
                className="block font-serif text-4xl leading-none text-primary-text"
              >
                “
              </span>
              <p className="mt-1 whitespace-pre-line">{person.quote}</p>
            </blockquote>
          )}
        </CardContent>
      </Card>
    </article>
  )
}
