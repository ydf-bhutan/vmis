import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  OrganizationType,
  OrganizationTypeInput,
} from "@/features/organization-types/types/organization-type"
import { plainTextToDescriptionHtml } from "@/lib/description"

type ApiType = {
  id: string
  code: string
  name: string
  description: string | null
  is_active: boolean
}
export const ORGANIZATION_TYPES_CHANGED_EVENT =
  "vmis-organization-types-changed"
const base = "/api/v1/admin/organization-types"
export async function deleteOrganizationType(id: string) {
  await authenticatedApiRequest<ApiResponse<null>>(
    `${base}/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
  changed()
}
function changed() {
  window.dispatchEvent(new Event(ORGANIZATION_TYPES_CHANGED_EVENT))
}
function mapType(row: ApiType, index = 0): OrganizationType {
  return {
    id: row.id,
    code: row.code,
    number: index + 1,
    name: row.name,
    active: row.is_active,
    description: row.description ?? "",
    descriptionHtml: plainTextToDescriptionHtml(row.description ?? ""),
  }
}
export async function getOrganizationTypes(): Promise<OrganizationType[]> {
  const rows: ApiType[] = []
  let page = 1
  let hasNext = true
  while (hasNext) {
    const response = await authenticatedApiRequest<
      PaginatedApiResponse<ApiType>
    >(`${base}?page=${page}&page_size=100`)
    rows.push(...response.data)
    hasNext = response.meta.has_next
    page++
  }
  return rows.map(mapType)
}
export async function saveOrganizationType(
  input: OrganizationTypeInput,
  id?: string
) {
  const payload = {
    name: input.name.trim(),
    description: input.description.trim() || null,
  }
  const response = await authenticatedApiRequest<ApiResponse<ApiType>>(
    id ? `${base}/${encodeURIComponent(id)}` : base,
    {
      method: id ? "PATCH" : "POST",
      body: JSON.stringify(
        id
          ? payload
          : {
              ...payload,
              code: `CUSTOM_${crypto.randomUUID().replaceAll("-", "").toUpperCase()}`,
            }
      ),
    }
  )
  changed()
  return mapType(response.data)
}
export async function updateOrganizationTypeStatus(
  id: string,
  active: boolean
) {
  await authenticatedApiRequest<ApiResponse<ApiType>>(
    `${base}/${encodeURIComponent(id)}/${active ? "activate" : "deactivate"}`,
    { method: "POST" }
  )
  changed()
}

export async function importBrowserOrganizationTypes() {
  const stored = window.localStorage.getItem("vmis.demo-organization-types.v1")
  if (!stored) throw new Error("There are no saved browser records to import.")
  const parsed: unknown = JSON.parse(stored)
  if (!Array.isArray(parsed))
    throw new Error("The browser records are invalid.")
  const existing = await getOrganizationTypes()
  const names = new Set(existing.map((row) => row.name.trim().toLowerCase()))
  let imported = 0
  for (const item of parsed) {
    if (
      !item ||
      typeof item !== "object" ||
      typeof item.name !== "string" ||
      typeof item.description !== "string" ||
      typeof item.active !== "boolean"
    )
      throw new Error(
        "A saved browser record is invalid. The original records have been preserved."
      )
    const name = item.name.trim()
    if (names.has(name.toLowerCase())) continue
    const row = await saveOrganizationType({
      name,
      description: item.description,
      descriptionHtml: plainTextToDescriptionHtml(item.description),
    })
    if (!item.active) await updateOrganizationTypeStatus(row.id, false)
    names.add(name.toLowerCase())
    imported++
  }
  // Never clear legacy browser data; retain it for recovery and comparison.
  return imported
}
