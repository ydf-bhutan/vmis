export const permissionDefinitions = [
  { code: "users.read", label: "View Users", group: "User Management" },
  { code: "users.create", label: "Create Users", group: "User Management" },
  {
    code: "users.update",
    label: "Update User Accounts",
    group: "User Management",
  },
  {
    code: "users.deactivate",
    label: "Activate / Deactivate Users",
    group: "User Management",
  },
  { code: "roles.read", label: "View Roles", group: "User Management" },
  { code: "roles.create", label: "Create Roles", group: "User Management" },
  { code: "roles.update", label: "Update Roles", group: "User Management" },
  { code: "roles.delete", label: "Delete Roles", group: "User Management" },
  {
    code: "roles.assign",
    label: "Manage Roles & Permissions",
    group: "User Management",
  },
  {
    code: "permissions.read",
    label: "View Permission Catalog",
    group: "User Management",
  },
  {
    code: "settings.read",
    label: "View Organization Settings",
    group: "Organization & Administration",
  },
  {
    code: "settings.update",
    label: "Manage Organization Settings",
    group: "Organization & Administration",
  },
  {
    code: "reports.read",
    label: "View Reports",
    group: "Organization & Administration",
  },
  {
    code: "activities.read",
    label: "View Activities",
    group: "Event Management",
  },
  {
    code: "activities.create",
    label: "Create Activities",
    group: "Event Management",
  },
  {
    code: "activities.update",
    label: "Update Activities",
    group: "Event Management",
  },
  {
    code: "activities.delete",
    label: "Delete Activities",
    group: "Event Management",
  },
  {
    code: "registrations.read",
    label: "View Registrations",
    group: "Event Management",
  },
  {
    code: "registrations.create",
    label: "Manage Registrations",
    group: "Event Management",
  },
  {
    code: "registrations.cancel",
    label: "Cancel Registrations",
    group: "Event Management",
  },
  {
    code: "checkins.read",
    label: "View Attendance",
    group: "Event Management",
  },
  {
    code: "checkins.record",
    label: "Record Attendance",
    group: "Event Management",
  },
  {
    code: "hours.read",
    label: "View Volunteer Hours",
    group: "Event Management",
  },
  {
    code: "hours.verify",
    label: "Verify Volunteer Hours",
    group: "Event Management",
  },
  { code: "events.read", label: "View Events", group: "Event Management" },
  {
    code: "events.create",
    label: "Create Event Drafts",
    group: "Event Management",
  },
  {
    code: "events.update",
    label: "Update Event Drafts",
    group: "Event Management",
  },
  {
    code: "events.publish",
    label: "Submit Events for Approval",
    group: "Event Management",
  },
  {
    code: "events.approve",
    label: "Approve or Reject Events",
    group: "Event Management",
  },
  { code: "events.cancel", label: "Cancel Events", group: "Event Management" },
  {
    code: "events.archive",
    label: "Archive Events",
    group: "Event Management",
  },
  {
    code: "events.delete",
    label: "Delete Event Drafts",
    group: "Event Management",
  },
  {
    code: "profile.read",
    label: "View Volunteer Profiles",
    group: "Event Management",
  },
  {
    code: "profile.update",
    label: "Update Volunteer Profiles",
    group: "Event Management",
  },
] as const

// The backend catalog can grow without a frontend release.
export type PermissionCode = string
