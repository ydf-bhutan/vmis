import { KnowledgeTextPage } from "@/features/knowledge/pages/knowledge-text-page"

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ documentId: string }>
  searchParams: Promise<Record<string, string | string[] | undefined>>
}) {
  const [{ documentId }, { version, section }] = await Promise.all([
    params,
    searchParams,
  ])
  return (
    <KnowledgeTextPage
      documentId={documentId}
      versionId={typeof version === "string" ? version : undefined}
      section={
        typeof section === "string" && /^\d{1,5}$/.test(section)
          ? Number(section)
          : undefined
      }
    />
  )
}
