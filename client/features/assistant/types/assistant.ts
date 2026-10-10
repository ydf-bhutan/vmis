export type AssistantTask = "report" | "matching" | "onboarding" | "summary"

export type DemoEvent = {
  id: string
  title: string
  date: string
  location: string
  registered: number
  verified: number
  pending: number
  hours: number
  notes: string
}

export type Attachment = {
  id: string
  name: string
  size: number
}

export type AssistantResult = {
  task: AssistantTask
  event: DemoEvent
  title: string
  description: string
  points: string[]
  sources: { title: string; detail: string }[]
  report?: string
}

export type AssistantMessage =
  | { id: string; role: "user"; text: string; attachments: Attachment[] }
  | { id: string; role: "assistant"; result: AssistantResult }

export type DemoRequest = {
  task: AssistantTask
  event: DemoEvent
  text: string
  notes: string
  attachments: Attachment[]
}
