import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import { uploadFile } from "@/lib/api/file-upload"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import { fileType } from "../lib/files"
import type {
  KnowledgeDetails,
  KnowledgeDocument,
  KnowledgeFilters,
  KnowledgeOptions,
  KnowledgeSection,
  KnowledgeSource,
  KnowledgeSummary,
  QuestionResult,
} from "../types/knowledge"

const base = "/api/v1/knowledge"
const documents = `${base}/documents`
const documentPath = (id: string) => `${documents}/${encodeURIComponent(id)}`
const versionPath = (id: string, versionId: string) =>
  `${documentPath(id)}/versions/${encodeURIComponent(versionId)}`

async function data<T>(path: string, options?: RequestInit) {
  return (await request<ApiResponse<T>>(path, options)).data
}

const post = (body?: unknown): RequestInit => ({
  method: "POST",
  body: body === undefined ? undefined : JSON.stringify(body),
})

export function getKnowledgeOptions(signal?: AbortSignal) {
  return data<KnowledgeOptions>(`${documents}/options`, { signal })
}

export function listKnowledge(filters: KnowledgeFilters, signal?: AbortSignal) {
  const params = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
    sort_by: filters.sort_by,
    sort_order: filters.sort_order,
  })
  if (filters.search) params.set("search", filters.search)
  if (filters.status !== "ALL") params.set("status", filters.status)
  if (filters.category !== "ALL") params.set("category", filters.category)
  return request<PaginatedApiResponse<KnowledgeSummary>>(
    `${documents}?${params}`,
    { signal }
  )
}

export function getKnowledge(id: string, signal?: AbortSignal) {
  return data<KnowledgeDocument>(documentPath(id), { signal })
}

export function createKnowledge(input: KnowledgeDetails & KnowledgeSource) {
  return data<KnowledgeDocument>(documents, post(input))
}

export function updateKnowledge(id: string, input: KnowledgeDetails) {
  return data<KnowledgeDocument>(documentPath(id), {
    method: "PUT",
    body: JSON.stringify(input),
  })
}

export function addKnowledgeVersion(
  id: string,
  source: KnowledgeSource,
  expectedVersionId: string
) {
  return data<KnowledgeDocument>(
    `${documentPath(id)}/versions`,
    post({ ...source, expected_version_id: expectedVersionId })
  )
}

export function publishKnowledge(id: string, versionId: string) {
  return data<KnowledgeDocument>(
    `${documentPath(id)}/publish`,
    post({ version_id: versionId })
  )
}

export function knowledgeAction(id: string, action: "archive" | "restore") {
  return data<KnowledgeDocument>(`${documentPath(id)}/${action}`, post())
}

export async function deleteKnowledge(id: string) {
  await request<void>(documentPath(id), { method: "DELETE" })
}

export function retryKnowledgeVersion(id: string, versionId: string) {
  return data<KnowledgeDocument>(`${versionPath(id, versionId)}/retry`, post())
}

export function listKnowledgeSections(
  id: string,
  versionId: string,
  page: number,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({ page: String(page), page_size: "10" })
  return request<PaginatedApiResponse<KnowledgeSection>>(
    `${versionPath(id, versionId)}/sections?${params}`,
    { signal }
  )
}

/** An article as it was written, or what was read from a file, as Markdown. */
export function getKnowledgeText(
  id: string,
  versionId: string,
  signal?: AbortSignal
) {
  return data<{ version_id: string; content: string }>(
    `${versionPath(id, versionId)}/text`,
    { signal }
  )
}

export function correctKnowledgeText(
  id: string,
  versionId: string,
  content: string,
  expectedVersionId: string
) {
  return data<KnowledgeDocument>(
    `${versionPath(id, versionId)}/text`,
    post({ content, expected_version_id: expectedVersionId })
  )
}

export function knowledgeDownload(id: string, versionId: string) {
  return data<{ download_url: string }>(
    `${versionPath(id, versionId)}/download`
  )
}

export function askKnowledge(question: string, signal?: AbortSignal) {
  return data<QuestionResult>(`${base}/search`, {
    ...post({ question }),
    signal,
  })
}

export function uploadKnowledgeFile(
  file: File,
  purpose: string,
  onProgress?: (percent: number) => void
) {
  return uploadFile(file, { purpose, contentType: fileType(file), onProgress })
}
