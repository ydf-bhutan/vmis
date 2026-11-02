"use client"

import { useState, useTransition, type ReactNode } from "react"
import { useRouter } from "next/navigation"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  registrationOptions,
  registrationPaths,
  type RegistrationOption,
} from "../data/registration-paths"
import { RegistrationFormSkeleton } from "./registration-form-skeleton"

export type { RegistrationOption } from "../data/registration-paths"

export function RegistrationOptions({
  active,
  volunteerHref = registrationPaths.volunteer,
  children,
}: {
  active: RegistrationOption
  volunteerHref?:
    typeof registrationPaths.volunteer | "/dashboard/profile"
  children: ReactNode
}) {
  const router = useRouter()
  const [requested, setRequested] = useState(active)
  const [pending, startTransition] = useTransition()
  const selected = pending ? requested : active
  const destination = (kind: RegistrationOption) =>
    kind === "volunteer" ? volunteerHref : registrationPaths[kind]

  return (
    <Tabs
      value={selected}
      onValueChange={(value) => {
        const option = registrationOptions.find((item) => item.kind === value)
        if (!option || option.kind === selected) return
        setRequested(option.kind)
        startTransition(() =>
          router.push(destination(option.kind), { scroll: false })
        )
      }}
      className="w-full gap-8"
    >
      <TabsList aria-label="Registration options" activateOnFocus={false}>
        {registrationOptions.map((option) => (
          <TabsTrigger
            key={option.kind}
            value={option.kind}
            aria-label={option.label}
            onMouseEnter={() => router.prefetch(destination(option.kind))}
            onFocus={() => router.prefetch(destination(option.kind))}
          >
            <span className="sm:hidden">{option.shortLabel}</span>
            <span className="hidden sm:inline">{option.desktopLabel}</span>
          </TabsTrigger>
        ))}
      </TabsList>
      <TabsContent
        value={selected}
        aria-busy={pending}
        className="min-h-[640px]"
      >
        {pending && <RegistrationFormSkeleton />}
        <div hidden={pending}>{children}</div>
      </TabsContent>
    </Tabs>
  )
}
