import { useQuery } from "@tanstack/react-query"
import {
  getRecords,
  getRecord,
} from "@/features/focus-areas/api/focus-areas-api"
export function useRecords() {
  return useQuery({ queryKey: ["focus-areas", "list"], queryFn: getRecords })
}
export function useRecord(id: string, enabled: boolean) {
  return useQuery({
    queryKey: ["focus-areas", "detail", id],
    queryFn: () => getRecord(id),
    enabled,
  })
}
