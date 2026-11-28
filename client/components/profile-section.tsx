"use client"

import type { ReactNode } from "react"
import Link from "next/link"
import { Pencil, type LucideIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"

export function ProfileSection({
  title,
  description,
  icon: Icon,
  edit,
  children,
}: {
  title: string
  description?: string
  icon: LucideIcon
  edit?: string
  children: ReactNode
}) {
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>
          <h2 className="flex min-w-0 items-start gap-2">
            <span
              className="flex h-[1.375rem] shrink-0 items-center"
              aria-hidden
            >
              <Icon className="size-5 text-muted-foreground" />
            </span>
            <span className="min-w-0 [overflow-wrap:anywhere]">{title}</span>
          </h2>
        </CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
        {edit && (
          <CardAction>
            <Button
              variant="ghost"
              size="sm"
              nativeButton={false}
              role="link"
              render={<Link href={edit} />}
              aria-label={`Edit ${title.toLowerCase()}`}
            >
              <Pencil /> Edit
            </Button>
          </CardAction>
        )}
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  )
}

export function ProfileField({
  label,
  value,
  full = false,
}: {
  label: string
  value?: ReactNode
  full?: boolean
}) {
  return (
    <div className={full ? "min-w-0 sm:col-span-2" : "min-w-0"}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="mt-1 text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
        {value || <span className="text-muted-foreground">Not added yet</span>}
      </dd>
    </div>
  )
}
