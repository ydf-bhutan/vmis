import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type {
  ApiResourceCategory,
  ResourceCategoryInput,
} from "@/features/resource-categories/types/resource-category"

export async function getResourceCategories(): Promise<ApiResourceCategory[]> {
  const categories: ApiResourceCategory[] = []
  let page = 1
  let hasNext = true

  while (hasNext) {
    const response = await authenticatedApiRequest<
      PaginatedApiResponse<ApiResourceCategory>
    >(
      `/api/v1/resource-categories?page=${page}&page_size=100&sort_by=name&sort_order=asc`
    )
    categories.push(...response.data)
    hasNext = response.meta.has_next
    page += 1
  }

  return categories
}

export async function getResourceCategory(
  categoryId: string
): Promise<ApiResourceCategory> {
  const response = await authenticatedApiRequest<
    ApiResponse<ApiResourceCategory>
  >(`/api/v1/resource-categories/${encodeURIComponent(categoryId)}`)
  return response.data
}

export async function createResourceCategory(
  input: ResourceCategoryInput
): Promise<ApiResourceCategory> {
  const response = await authenticatedApiRequest<
    ApiResponse<ApiResourceCategory>
  >("/api/v1/resource-categories", {
    method: "POST",
    body: JSON.stringify(input),
  })
  return response.data
}

export async function updateResourceCategory(
  categoryId: string,
  input: ResourceCategoryInput
): Promise<ApiResourceCategory> {
  const response = await authenticatedApiRequest<
    ApiResponse<ApiResourceCategory>
  >(`/api/v1/resource-categories/${encodeURIComponent(categoryId)}`, {
    method: "PUT",
    body: JSON.stringify(input),
  })
  return response.data
}

export async function updateResourceCategoryStatus(
  categoryId: string,
  isActive: boolean
): Promise<ApiResourceCategory> {
  const response = await authenticatedApiRequest<
    ApiResponse<ApiResourceCategory>
  >(`/api/v1/resource-categories/${encodeURIComponent(categoryId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive }),
  })
  return response.data
}

export function deleteResourceCategory(id: string) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/resource-categories/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
}
