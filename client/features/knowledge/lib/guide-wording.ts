import type { GuideGroup, GuideState } from "../types/guide"

export const guideGroups: Record<GuideGroup, string> = {
  ACCOUNT: "Account and profile",
  ACTIVITIES: "Events and participation",
  PEOPLE: "People and Organizations / Institutions",
  COMMUNICATION: "Communication and resources",
  ADMINISTRATION: "Administration and reports",
  CATALOGS: "Categories & Frameworks",
}

export const guideStates: Record<GuideState, string> = {
  ORIGINAL: "Original text",
  EDITED: "Edited",
  UPDATE_AVAILABLE: "Newer text available",
  OFF: "Switched off",
}

export const labelOptions = (labels: Record<string, string>) =>
  Object.entries(labels).map(([value, label]) => ({ value, label }))
