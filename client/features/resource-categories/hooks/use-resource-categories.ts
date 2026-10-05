import { useQuery } from "@tanstack/react-query"

import { getResourceCategories, getResourceCategory } from "@/features/resource-categories/api/resource-categories-api"
import { resourceCategoryKeys } from "@/features/resource-categories/api/query-keys"

export function useResourceCategories() {
  return useQuery({
    queryKey: resourceCategoryKeys.list(),
    queryFn: getResourceCategories,
    enabled: typeof window !== "undefined",
  })
}

export function useResourceCategory(categoryId: string) {
  return useQuery({
    queryKey: resourceCategoryKeys.detail(categoryId),
    queryFn: () => getResourceCategory(categoryId),
    enabled: typeof window !== "undefined" && Boolean(categoryId),
  })
}
