import { KnowledgeDocumentPage } from "@/features/knowledge/pages/knowledge-document-page"

export default async function Page({
  params,
}: {
  params: Promise<{ documentId: string }>
}) {
  const { documentId } = await params
  return <KnowledgeDocumentPage documentId={documentId} />
}
