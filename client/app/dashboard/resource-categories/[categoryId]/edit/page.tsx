"use client"

import { useParams } from "next/navigation"

import { ResourceCategoryFormPage } from "@/features/resource-categories/pages/resource-category-form-page"

export default function Page() {
  const params = useParams<{ categoryId: string }>()
  return <ResourceCategoryFormPage categoryId={params.categoryId} />
}
