import { KnowledgeEditPage } from "@/features/knowledge/pages/knowledge-form-page"

export default async function Page({
  params,
}: {
  params: Promise<{ documentId: string }>
}) {
  const { documentId } = await params
  return <KnowledgeEditPage documentId={documentId} />
}
