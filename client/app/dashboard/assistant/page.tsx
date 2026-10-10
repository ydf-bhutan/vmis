import type { Metadata } from "next"
import { AssistantPage } from "@/features/assistant/pages/assistant-page"

export const metadata: Metadata = {
  title: "Vimo — VMIS Assistant",
  description:
    "A preview of task-focused AI assistance for VMIS programme coordination.",
}

export default function Page() {
  return <AssistantPage />
}
