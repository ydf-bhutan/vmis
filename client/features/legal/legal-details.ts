/** Shared facts for both legal pages. Update the date whenever the text changes. */
export const legalEffectiveDate = "16 December 2026"

export const legalContact = {
  organization: "Bhutan Youth Development Fund",
  address: "Post Box 255, Thimphu, Bhutan",
  email: "info@bhutanyouth.org",
  phone: "+975 2 327483",
  phoneHref: "tel:+9752327483",
} as const

export const legalLinks = [
  { label: "Privacy policy", href: "/privacy" },
  { label: "Terms of service", href: "/terms" },
] as const
