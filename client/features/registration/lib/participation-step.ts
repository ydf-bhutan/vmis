import {
  profilePaths,
  volunteerSetupPath,
} from "@/features/portfolios/lib/profile-paths"
import type { OnboardingStatus } from "../types/api"

type Participation = OnboardingStatus["volunteer"]

const VOLUNTEER_APPLICANT_ROLES = [
  "USER",
  "CLUSTER_COORDINATOR",
  "DZONGKHAG_COORDINATOR",
]

/** Matches the server: other roles cannot be changed through an application. */
export function canApplyAsVolunteer(roleCodes: readonly string[]) {
  return roleCodes.some((code) => VOLUNTEER_APPLICANT_ROLES.includes(code))
}

/** Matches the server: an administrator can never be appointed as a coordinator. */
export function canApplyAsCoordinator(roleCodes: readonly string[]) {
  return !roleCodes.includes("ADMIN")
}

export type ParticipationStep = {
  message: string
  action?: { label: string; href: string }
}

const viewProfile = { label: "Review my profile", href: profilePaths.overview }

/** What this person has to do next before they can register for events. */
export function participationStep(
  volunteer: Participation,
  roleCodes: readonly string[]
): ParticipationStep {
  const reasons = volunteer.blocking_reasons
  if (reasons.includes("ACCOUNT_NOT_ACTIVE"))
    return {
      message:
        "Your account needs to be active before you can register for events.",
    }
  if (reasons.includes("EMAIL_NOT_VERIFIED"))
    return {
      message: "Verify your email address to register for events.",
      action: viewProfile,
    }
  // Staff roles qualify without this reason, so it only concerns everyone else.
  if (reasons.includes("VOLUNTEER_ROLE_NOT_ASSIGNED")) {
    if (volunteer.application_status === "PENDING")
      return {
        message: "Your volunteer application is awaiting review.",
        action: { label: "View application status", href: viewProfile.href },
      }
    if (!canApplyAsVolunteer(roleCodes))
      return {
        message:
          "Your role does not include taking part in events. Ask an administrator to update it.",
      }
    if (volunteer.application_status === "REJECTED")
      return {
        message:
          "Your volunteer application was rejected. Review the decision before applying again.",
        action: viewProfile,
      }
    return {
      message: "Apply as a volunteer to register for events.",
      action: { label: "Apply as a volunteer", href: volunteerSetupPath },
    }
  }
  if (reasons.includes("PROFILE_INCOMPLETE"))
    return {
      message: "Complete your personal details to register for events.",
      action: {
        label: "Complete personal details",
        href: profilePaths.personal,
      },
    }

  const membership = reasons.includes("ORGANIZATION_MEMBERSHIP_NOT_ACTIVE")
  const consent = reasons.includes("PARENT_GUARDIAN_CONSENT_NOT_VERIFIED")
  const membershipPending =
    volunteer.organization_membership_status === "PENDING"
  const consentPending = volunteer.consent_status === "PENDING"
  // Offer work the person can do before anything a reviewer still has to do.
  if (membership && !membershipPending)
    return {
      message:
        "You need an approved Organization / Institution membership to register for events.",
      action: {
        label: "Review my membership",
        href: "/dashboard/my-organizations",
      },
    }
  if (consent && !consentPending)
    return {
      message: "Submit or update your guardian consent to register for events.",
      action: {
        label: "Manage guardian consent",
        href: profilePaths.participation,
      },
    }
  if (membership)
    return {
      message:
        "Your Organization / Institution membership is awaiting approval.",
      action: {
        label: "View my membership",
        href: "/dashboard/my-organizations",
      },
    }
  if (consent)
    return {
      message: "Your guardian consent is awaiting verification.",
      action: {
        label: "View guardian consent",
        href: profilePaths.participation,
      },
    }
  return {
    message:
      "Complete your participation requirements before registering for an event.",
    action: viewProfile,
  }
}
