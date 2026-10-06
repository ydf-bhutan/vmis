"use client"

import { useEffect, useState } from "react"
import {
  getDemoOrganizationTypes,
  ORGANIZATION_TYPES_CHANGED_EVENT,
} from "@/features/organization-types/lib/demo-organization-type-storage"
import type { OrganizationType } from "@/features/organization-types/types/organization-type"

export function useDemoOrganizationTypes() {
  const [organizationTypes, setOrganizationTypes] = useState<
    OrganizationType[] | null
  >(null)
  useEffect(() => {
    const update = () => setOrganizationTypes(getDemoOrganizationTypes())
    update()
    window.addEventListener("storage", update)
    window.addEventListener(ORGANIZATION_TYPES_CHANGED_EVENT, update)
    return () => {
      window.removeEventListener("storage", update)
      window.removeEventListener(ORGANIZATION_TYPES_CHANGED_EVENT, update)
    }
  }, [])
  return organizationTypes
}
