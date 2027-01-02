import {
  BookOpen,
  CalendarCheck,
  CalendarDays,
  ChartColumn,
  CircleCheck,
  Clock,
  ListChecks,
  Megaphone,
  Search,
  type LucideIcon,
} from "lucide-react"
import type { PermissionCode } from "@/features/permissions/types/permission"

export type Suggestion = { text: string; icon: LucideIcon }
type Starter = Suggestion & {
  // The slash command that asks this question.
  command?: string
  needs: readonly PermissionCode[]
  // Shown first on a matching page, and nowhere else.
  page?: RegExp
}

const LIMIT = 4
const PERSONAL = "assistant.personal.use"
const COORDINATION = "assistant.coordination.use"
const RECORD = "[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"

// Presentation only: the server decides what Vimo can read for each account.
const starters: readonly Starter[] = [
  {
    text: "Can I join this event?",
    icon: CircleCheck,
    needs: [PERSONAL, "activities.read"],
    page: new RegExp(`^/dashboard/volunteer-events/${RECORD}`, "i"),
  },
  {
    text: "How is this event going?",
    icon: CalendarCheck,
    needs: [COORDINATION, "events.read"],
    page: new RegExp(`^/dashboard/events/${RECORD}`, "i"),
  },
  {
    text: "Summarize this announcement",
    icon: Megaphone,
    needs: [PERSONAL],
    page: new RegExp(`^/dashboard/announcements/${RECORD}/?$`, "i"),
  },
  {
    text: "Summarize my unread notifications",
    icon: ListChecks,
    needs: [PERSONAL],
    page: /^\/dashboard\/notifications\/?$/,
  },
  {
    text: "What needs my attention today?",
    command: "brief",
    icon: ListChecks,
    needs: [PERSONAL],
  },
  {
    text: "Which of my events are coming up?",
    command: "events",
    icon: CalendarCheck,
    needs: [COORDINATION, "events.read"],
  },
  {
    text: "Compare verified participation last month with the month before",
    command: "compare",
    icon: ChartColumn,
    needs: ["assistant.reporting.use"],
  },
  {
    text: "What's on my schedule this week?",
    command: "schedule",
    icon: CalendarDays,
    needs: [PERSONAL, "activities.read"],
  },
  {
    text: "Find volunteer events I can join",
    command: "find",
    icon: Search,
    needs: [PERSONAL, "activities.read"],
  },
  {
    text: "How many service hours have I verified?",
    command: "hours",
    icon: Clock,
    needs: [PERSONAL, "hours.read"],
  },
  {
    text: "How do I update my profile photo?",
    icon: BookOpen,
    needs: ["assistant.guidance.use"],
  },
]

export function questionCommands(
  can: (permissions: readonly PermissionCode[]) => boolean
) {
  return starters.flatMap(({ command, text, icon, needs }) =>
    command && can(needs)
      ? [{ name: command, description: text, question: text, icon }]
      : []
  )
}

export function suggestionsFor(
  pathname: string,
  can: (permissions: readonly PermissionCode[]) => boolean
): Suggestion[] {
  const allowed = starters.filter((starter) => can(starter.needs))
  return [
    ...allowed.filter((starter) => starter.page?.test(pathname)),
    ...allowed.filter((starter) => !starter.page),
  ].slice(0, LIMIT)
}
