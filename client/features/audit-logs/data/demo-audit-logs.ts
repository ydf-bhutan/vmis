import type { AuditLog } from "@/features/audit-logs/types/audit-log"

// Frontend fixtures only. Replace with an authorized, read-only audit API.
export const demoAuditLogs: readonly AuditLog[] = [
  {
    id: "audit-001",
    timestamp: "2026-03-05 10:15:00",
    action: "Approved Volunteer",
    module: "Volunteer Management",
    status: "SUCCESS",
    actor: {
      name: "Dorji Dema",
      email: "dorjidema@bydf.org.bt",
      role: "Cluster Coordinator",
      school: "Motithang Higher Secondary School",
    },
    target: {
      id: "VOL-2026-0124",
      name: "Pema Choden",
      type: "Volunteer Application",
    },
    description:
      "Dorji Dema approved Pema Choden’s volunteer registration after reviewing the submitted information.",
  },
  {
    id: "audit-002",
    timestamp: "2026-03-05 10:15:00",
    action: "Created Event",
    module: "Event Management",
    status: "SUCCESS",
    actor: {
      name: "Kinley Zam",
      email: "kinleyzam@bydf.org.bt",
      role: "Event Coordinator",
      school: "Bhutan Youth Development Fund",
    },
    target: {
      id: "EVT-2026-0038",
      name: "Community Clean-up",
      type: "Volunteer Event",
    },
    description:
      "Kinley Zam created the Community Clean-up event and recorded its schedule and volunteer requirements.",
  },
  {
    id: "audit-003",
    timestamp: "2026-03-05 10:15:00",
    action: "Verified Hours",
    module: "Volunteer Hours",
    status: "SUCCESS",
    actor: {
      name: "Suk Bdr Subba",
      email: "suksubba@bydf.org.bt",
      role: "Cluster Coordinator",
      school: "Bhutan Youth Development Fund",
    },
    target: {
      id: "HRS-2026-0086",
      name: "Pema Choden",
      type: "Volunteer Hours",
    },
    description:
      "Suk Bdr Subba verified six volunteer hours for Pema Choden after reviewing the attendance record.",
  },
  {
    id: "audit-004",
    timestamp: "2026-03-05 10:15:00",
    action: "Updated Profile",
    module: "Volunteer Profiles",
    status: "SUCCESS",
    actor: {
      name: "Nima Dema",
      email: "nimadema@bydf.org.bt",
      role: "Administrator",
      school: "Bhutan Youth Development Fund",
    },
    target: {
      id: "VOL-2026-0124",
      name: "Pema Choden",
      type: "Volunteer Profile",
    },
    description:
      "Nima Dema updated Pema Choden’s volunteer profile contact information.",
  },
  {
    id: "audit-005",
    timestamp: "2026-03-05 10:15:00",
    action: "Exported Records",
    module: "Reports",
    status: "SUCCESS",
    actor: {
      name: "Ugyen Phuntsho",
      email: "ugyenphuntsho@bydf.org.bt",
      role: "Administrator",
      school: "Bhutan Youth Development Fund",
    },
    target: {
      id: "RPT-2026-0012",
      name: "Volunteer Activity Report",
      type: "Report Export",
    },
    description:
      "Ugyen Phuntsho exported the volunteer activity report as a CSV file.",
  },
]
