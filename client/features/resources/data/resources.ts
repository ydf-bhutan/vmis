export type ResourceKind = "document" | "video"

export type ResourceItem = {
  id: string
  title: string
  description: string
  kind: ResourceKind
  year: number
  format: "PDF" | "DOCX"
  size: string
  date: string
  timestamp: number
  href: string
}

export const resources: readonly ResourceItem[] = [
  {
    id: "handbook-yvia",
    title: "Handbook Y-VIA",
    description:
      "Guidance for understanding Y-VIA, organizing activities and supporting youth volunteer participation.",
    kind: "document",
    year: 2026,
    format: "DOCX",
    size: "608 KB",
    date: "Oct 4, 2026",
    timestamp: Date.UTC(2026, 9, 4),
    href: "/resources/handbook-yvia.docx",
  },
  {
    id: "y-via-flyer",
    title: "Y-VIA Flyer",
    description:
      "A visual introduction to Young Volunteers In Action and opportunities to participate in the network.",
    kind: "document",
    year: 2026,
    format: "PDF",
    size: "16.7 MB",
    date: "Oct 4, 2026",
    timestamp: Date.UTC(2026, 9, 4),
    href: "/resources/y-via-flyer.pdf",
  },
  {
    id: "terms-of-reference",
    title: "Terms of Reference for Y-VIA Coordinators and Volunteers",
    description:
      "Roles, responsibilities and expectations for volunteers and coordinators across the Y-VIA network.",
    kind: "document",
    year: 2026,
    format: "DOCX",
    size: "456 KB",
    date: "Oct 4, 2026",
    timestamp: Date.UTC(2026, 9, 4),
    href: "/resources/terms-of-reference-yvia-coordinators-volunteers.docx",
  },
  {
    id: "child-safeguarding-policy",
    title: "Internal Child Safeguarding & Protection Policy — YDF",
    description:
      "YDF’s policy and safeguarding standards for protecting children and young people involved in its work.",
    kind: "document",
    year: 2026,
    format: "PDF",
    size: "4.8 MB",
    date: "Oct 4, 2026",
    timestamp: Date.UTC(2026, 9, 4),
    href: "/resources/child-safeguarding-protection-policy-ydf.pdf",
  },
]
