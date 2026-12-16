import Image from "next/image"
import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { publicPageFont } from "@/features/landing/public-page-font"
import { LegalLinks } from "@/features/legal/components/legal-links"
import { legalContact } from "@/features/legal/legal-details"
import { cn } from "@/lib/utils"

const footerGroups = [
  {
    id: "footer-explore",
    title: "Explore",
    links: [
      { label: "About us", href: "/about-us" },
      { label: "Events", href: "/events" },
      { label: "Coordinators", href: "/coordinators" },
      { label: "Resources", href: "/resources" },
    ],
  },
  {
    id: "footer-take-part",
    title: "Take part",
    links: [
      { label: "Sign up", href: "/signup" },
      { label: "Log in", href: "/login" },
    ],
  },
] as const

const linkStyles =
  "inline-flex min-h-11 items-center gap-1 text-[#50473d] underline-offset-4 transition-colors hover:text-primary-text hover:underline focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring motion-reduce:transition-none sm:min-h-9"

const socialLinks = [
  {
    label: "YDF on Instagram",
    href: "https://www.instagram.com/ydfse_bhutan/",
    platform: "instagram",
  },
  {
    label: "YDF on Facebook",
    href: "https://www.facebook.com/BHUTAN.YDF/",
    platform: "facebook",
  },
  {
    label: "YDF on YouTube",
    href: "https://www.youtube.com/channel/UC7qPjm1A_2u70uBUYoKsAdg",
    platform: "youtube",
  },
] as const

function SocialIcon({
  platform,
}: {
  platform: (typeof socialLinks)[number]["platform"]
}) {
  if (platform === "instagram") {
    return (
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        className="size-4"
      >
        <rect x="3" y="3" width="18" height="18" rx="5" />
        <circle cx="12" cy="12" r="4" />
        <circle cx="17.5" cy="6.5" r="0.75" fill="currentColor" stroke="none" />
      </svg>
    )
  }

  if (platform === "facebook") {
    return (
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        fill="currentColor"
        className="size-4"
      >
        <path d="M13.4 21v-8h2.7l.4-3.1h-3.1v-2c0-.9.3-1.6 1.6-1.6h1.7V3.5c-.3 0-1.3-.2-2.5-.2-2.5 0-4.2 1.5-4.2 4.3v2.3H7.2V13H10v8h3.4Z" />
      </svg>
    )
  }

  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      className="size-4"
    >
      <rect x="3" y="5" width="18" height="14" rx="4" />
      <path d="m10 9 5 3-5 3z" fill="currentColor" stroke="none" />
    </svg>
  )
}

export function Footer() {
  return (
    <footer
      className={cn(
        publicPageFont.variable,
        "bg-[#fff7ec] px-4 pt-16 pb-8 text-sm text-[#29231d] sm:px-6 sm:pt-20 lg:px-8"
      )}
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="grid gap-14 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:gap-20">
          <div>
            <Link
              href="/"
              aria-label="Y-VIA home"
              className="inline-block focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
            >
              <Image
                src="/images/brand/logo.png"
                alt=""
                width={400}
                height={399}
                sizes="72px"
                className="size-18 object-contain"
              />
            </Link>
            <p className="mt-7 [font-family:var(--font-public-heading),Georgia,serif] text-3xl leading-[1.2] font-medium tracking-tight sm:text-4xl">
              Be the change.
              <br />
              Lead with purpose.
              <br />
              Serve with heart.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-x-6 gap-y-10 sm:grid-cols-[1fr_1.2fr_1.4fr]">
            {footerGroups.map(({ id, title, links }) => (
              <nav key={id} aria-labelledby={id}>
                <h2 id={id} className="font-medium">
                  {title}
                </h2>
                <ul className="mt-3">
                  {links.map(({ label, href }) => (
                    <li key={href}>
                      <Link href={href} className={linkStyles}>
                        {label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </nav>
            ))}
            <section
              aria-labelledby="footer-contact"
              className="col-span-2 sm:col-span-1"
            >
              <h2 id="footer-contact" className="font-medium">
                Contact YDF
              </h2>
              <address className="mt-3 not-italic">
                <ul>
                  <li>
                    <a
                      href={`mailto:${legalContact.email}`}
                      className={linkStyles}
                    >
                      {legalContact.email}
                    </a>
                  </li>
                  <li>
                    <a href={legalContact.phoneHref} className={linkStyles}>
                      {legalContact.phone}
                    </a>
                  </li>
                  <li>
                    <a
                      href="https://www.bhutanyouth.org/"
                      target="_blank"
                      rel="noopener noreferrer"
                      className={linkStyles}
                    >
                      bhutanyouth.org
                      <ArrowUpRight aria-hidden="true" className="size-3.5" />
                    </a>
                  </li>
                </ul>
              </address>
              <ul aria-label="YDF social media" className="mt-3 -ml-3 flex">
                {socialLinks.map(({ label, href, platform }) => (
                  <li key={platform}>
                    <a
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label={label}
                      className="grid size-11 place-items-center rounded-full text-[#50473d] transition-colors hover:bg-[#f6e8d5] hover:text-primary-text focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring motion-reduce:transition-none"
                    >
                      <SocialIcon platform={platform} />
                    </a>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </div>

        <div className="mt-16 flex flex-col gap-2 border-t border-[#eadbc9] pt-6 text-[#50473d] sm:mt-20 md:flex-row md:items-center md:justify-between">
          <p className="leading-6">
            &copy; {new Date().getFullYear()} Bhutan Youth Development Fund
          </p>
          <LegalLinks linkClassName="inline-flex min-h-11 items-center transition-colors hover:text-primary-text focus-visible:outline-ring motion-reduce:transition-none md:min-h-0" />
        </div>
      </div>
    </footer>
  )
}
