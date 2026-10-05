export const resourceCategoryKeys = {
  all: ["resource-categories"] as const,
  list: () => [...resourceCategoryKeys.all, "list"] as const,
  detail: (categoryId: string) => [...resourceCategoryKeys.all, "detail", categoryId] as const,
}
