import type {
  AssistantResult,
  AssistantTask,
  DemoEvent,
  DemoRequest,
} from "../types/assistant"

// Deliberately separate fixtures from application APIs. None are live VMIS records.
export const demoEvents: DemoEvent[] = [
  {
    id: "demo-cleanup",
    title: "Community clean-up",
    date: "3 October 2026",
    location: "Kabjisa, Thimphu",
    registered: 36,
    verified: 32,
    pending: 4,
    hours: 96,
    notes:
      "Volunteers collected litter and sorted recyclable materials. The coordinator recorded a need for additional collection bags.",
  },
  {
    id: "demo-reading",
    title: "School reading day",
    date: "5 October 2026",
    location: "Thimphu",
    registered: 24,
    verified: 24,
    pending: 0,
    hours: 48,
    notes:
      "Volunteers supported small-group reading activities and prepared books for the school library.",
  },
]

export const tasks: {
  value: AssistantTask
  label: string
  description: string
  prompt: string
}[] = [
  {
    value: "report",
    label: "Prepare an event report",
    description: "Bring together attendance, hours, and coordinator notes.",
    prompt:
      "Help me prepare a completion report for this event. Show anything that still needs review.",
  },
  {
    value: "matching",
    label: "Plan a volunteer shortlist",
    description: "Identify the requirements for a suitable event team.",
    prompt:
      "Help me plan a volunteer shortlist for this event. What requirements should I confirm?",
  },
  {
    value: "onboarding",
    label: "Understand onboarding",
    description: "Get clear next steps for participation readiness.",
    prompt:
      "Explain the steps a volunteer needs to complete before participating in an event.",
  },
  {
    value: "summary",
    label: "Summarize event records",
    description: "See the recorded figures and outstanding information.",
    prompt:
      "Summarize the records for this event and explain what is still pending.",
  },
]

export const MAX_PROMPT_LENGTH = 2000
export const MAX_ATTACHMENTS = 3
export const MAX_FILE_SIZE = 10 * 1024 * 1024

export function createDemoResult(request: DemoRequest): AssistantResult {
  const { event, task, notes } = request
  const sources = [
    {
      title: "Sample event details",
      detail: `${event.title} · ${event.date} · ${event.location}. This is an illustrative event record.`,
    },
    {
      title: "Sample attendance summary",
      detail: `${event.registered} registrations, ${event.verified} verified participants, ${event.pending} pending reviews, and ${event.hours} verified service hours. These figures are demo data.`,
    },
    { title: "Sample coordinator notes", detail: event.notes },
    ...(notes.trim()
      ? [
          {
            title: "Your additional notes",
            detail: `${notes.trim()} (User-provided, unverified.)`,
          },
        ]
      : []),
  ]

  if (task === "report") {
    const pending = event.pending > 0
    return {
      task,
      event,
      title: pending
        ? "Your draft is ready. Attendance still needs review."
        : "Your event report draft is ready to review.",
      description:
        "This scripted example uses the selected sample event. Review and edit the draft before using it.",
      points: [
        `${event.verified} participants and ${event.hours} service hours are marked verified in the sample records.`,
        pending
          ? `${event.pending} attendance records are pending. The draft excludes their hours and remains provisional.`
          : "All sample attendance records are marked verified. The report still needs coordinator review.",
        "Check the activity description and add documented outcomes or challenges. No report has been submitted.",
      ],
      sources,
      report: `DEMO REPORT — ${pending ? "PROVISIONAL" : "DRAFT"}\n\n${event.title}\n${event.date} · ${event.location}\n\nParticipation\nThe sample records show ${event.registered} registrations and ${event.verified} verified participants. Verified service hours total ${event.hours}.${pending ? ` ${event.pending} attendance records remain pending; their hours are excluded.` : " No attendance reviews are pending in this example."}\n\nActivity summary\n${event.notes}\n\nCoordinator follow-up\n${pending ? "Complete the outstanding attendance reviews before finalizing the report. " : ""}Confirm the recorded activity details and add evidence of outcomes where available.${notes.trim() ? `\n\nAdditional notes (unverified)\n${notes.trim()}` : ""}\n\nThis is a frontend demonstration using fictional programme records. It is not an official VMIS report.`,
    }
  }

  if (task === "matching") {
    return {
      task,
      event,
      title: "Start with the team's requirements.",
      description:
        "This preview demonstrates the planning response. A real shortlist needs authorized volunteer profiles and verified evidence.",
      points: [
        "Confirm the number of volunteers, responsibilities, and any required qualifications.",
        "Separate mandatory eligibility and schedule constraints from preferred experience.",
        "Review supporting evidence and availability before selecting or inviting anyone. No volunteers have been selected.",
      ],
      sources: [sources[0]],
    }
  }

  if (task === "onboarding") {
    return {
      task,
      event,
      title: "A clear path to participation.",
      description:
        "This is a general sample checklist, not a check of your account or an eligibility decision.",
      points: [
        "Verify the account email and complete the required personal profile fields.",
        "Confirm the required organization / institution affiliation and consent review under the configured programme policy.",
        "Check event-specific eligibility, registration deadlines, and capacity. A coordinator handles any required reviews.",
      ],
      sources: [
        {
          title: "Sample onboarding checklist",
          detail:
            "Illustrative account, profile, affiliation, and consent steps. Live VMIS policy and your account status have not been retrieved.",
        },
      ],
    }
  }

  return {
    task,
    event,
    title: "Here is the event at a glance.",
    description:
      "This summary reflects the selected sample event only. It is not a programme-wide analysis.",
    points: [
      `${event.verified} of ${event.registered} registrations have verified participation in this example.`,
      `${event.hours} service hours are marked verified; pending hours are excluded.`,
      event.pending
        ? `${event.pending} pending reviews mean the recorded totals are not final.`
        : "No attendance reviews are pending in this example. Recorded participation does not establish community impact.",
    ],
    sources,
  }
}
