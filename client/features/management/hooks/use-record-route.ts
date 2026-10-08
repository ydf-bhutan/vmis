"use client"

import { useParams, useRouter } from "next/navigation"

export function useRecordRoute(base: string): [string, (id: string) => void] {
  const params = useParams<{ id?: string }>()
  const router = useRouter()
  return [
    params.id ?? "",
    (id) => router.push(id ? `${base}/${encodeURIComponent(id)}` : base),
  ]
}
