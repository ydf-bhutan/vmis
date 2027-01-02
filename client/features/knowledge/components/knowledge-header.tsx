"use client"

import { useRouter } from "next/navigation"
import { BookOpenText } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"

const pages = {
  documents: "/dashboard/knowledge-base",
  guides: "/dashboard/knowledge-base/guides",
}

/** The title and tabs shared by the two lists of what Vimo knows. */
export function KnowledgeHeader({ current }: { current: keyof typeof pages }) {
  const router = useRouter()
  return (
    <>
      <PageTitle icon={BookOpenText}>Knowledge Base</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        {current === "documents"
          ? "Documents and articles Vimo uses to answer questions."
          : "Short guides Vimo uses to explain how VMIS works. Vimo links the page each guide describes."}
      </p>
      <Tabs
        className="mt-6"
        value={current}
        onValueChange={(value) =>
          router.push(pages[value as keyof typeof pages], { scroll: false })
        }
      >
        <TabsList aria-label="Knowledge Base">
          <TabsTrigger value="documents">Documents</TabsTrigger>
          <TabsTrigger value="guides">Platform guides</TabsTrigger>
        </TabsList>
      </Tabs>
    </>
  )
}
