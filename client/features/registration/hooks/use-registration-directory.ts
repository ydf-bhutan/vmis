"use client"

import { useQuery } from "@tanstack/react-query"
import { loadDirectory } from "@/features/registration/api/registration-api"

export function useRegistrationDirectory() {
  return useQuery({
    queryKey: ["registration", "directory"],
    queryFn: ({ signal }) => loadDirectory(signal),
    staleTime: 60_000,
  })
}
