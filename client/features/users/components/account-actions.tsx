"use client"

import Link from "next/link"
import { ChevronDown, EllipsisVertical, type LucideIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

export type AccountAction = {
  label: string
  icon: LucideIcon
  href?: string
  onSelect?: () => void
  pending?: boolean
  destructive?: boolean
}

/** One safe action is a plain button; several share the "Other actions" menu. */
export function AccountActions({ actions }: { actions: AccountAction[] }) {
  if (!actions.length) return null
  const [only] = actions
  if (actions.length === 1 && !only.destructive) {
    const content = (
      <>
        <only.icon className="size-4" /> {only.label}
      </>
    )
    return only.href ? (
      <Button
        variant="outline"
        nativeButton={false}
        role="link"
        render={<Link href={only.href} />}
      >
        {content}
      </Button>
    ) : (
      <Button
        type="button"
        variant="outline"
        onClick={only.onSelect}
        loading={only.pending}
        disabled={only.pending}
      >
        {content}
      </Button>
    )
  }
  return <AccountActionsMenu actions={actions} />
}

/** Pass rowName for the three-dot menu in a table row. */
export function AccountActionsMenu({
  actions,
  rowName,
}: {
  actions: AccountAction[]
  rowName?: string
}) {
  const pending = actions.some((action) => action.pending)
  return (
    <DropdownMenu>
      {rowName ? (
        <DropdownMenuTrigger
          disabled={pending}
          render={
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={`Actions for ${rowName}`}
            />
          }
        >
          <EllipsisVertical className="size-4" />
        </DropdownMenuTrigger>
      ) : (
        <DropdownMenuTrigger
          disabled={pending}
          render={<Button variant="outline" loading={pending} />}
        >
          Other actions <ChevronDown className="size-4" />
        </DropdownMenuTrigger>
      )}
      <DropdownMenuContent align="end" className="w-max min-w-48">
        {actions.map((action, index) => (
          <ActionItem
            key={action.label}
            action={action}
            separated={Boolean(action.destructive && index)}
          />
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function ActionItem({
  action,
  separated,
}: {
  action: AccountAction
  separated: boolean
}) {
  return (
    <>
      {separated && <DropdownMenuSeparator />}
      <DropdownMenuItem
        variant={action.destructive ? "destructive" : "default"}
        onClick={action.onSelect}
        render={action.href ? <Link href={action.href} /> : undefined}
      >
        <action.icon /> {action.label}
      </DropdownMenuItem>
    </>
  )
}
