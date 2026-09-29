import Image from "next/image"
import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import hillsArtwork from "@/assets/abstract-rounded-hills.webp"

const footerGroups = [
  {
    title: "Explore Y-VIA",
    links: [
      { label: "About Us", href: "/about-us" },
      { label: "Coordinators", href: "/#get-started" },
      { label: "Resources", href: "/#opportunities" },
    ],
  },
  {
    title: "Get involved",
    links: [
      { label: "Volunteer with Y-VIA", href: "/#opportunities" },
      { label: "Join as coordinator", href: "/#get-started" },
      { label: "Login to VMIS", href: "/login", showArrow: true },
      {
        label: "Visit YDF",
        href: "https://www.bhutanyouth.org/",
        external: true,
      },
    ],
  },
] as const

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
      id="about"
      className="relative isolate overflow-hidden bg-background text-foreground"
    >
      <Image
        src={hillsArtwork}
        alt=""
        aria-hidden="true"
        sizes="100vw"
        className="pointer-events-none absolute inset-x-0 bottom-0 -z-10 h-auto w-full opacity-20"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10 bg-linear-to-b from-background/70 via-transparent to-background/10"
      />

      <div
        id="get-started"
        className="mx-auto w-full max-w-5xl px-6 pt-12 pb-5 sm:px-8 sm:pt-14"
      >
        <div className="grid gap-10 pb-8 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] md:gap-16">
          <div className="max-w-[17rem]">
            <Link
              href="/#top"
              aria-label="Y-VIA home"
              className="inline-flex rounded-md focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
            >
              <Image
                src="/logo-no-bg.png"
                alt="Y-VIA, Youth Development Fund"
                width={400}
                height={399}
                sizes="52px"
                className="size-14 object-contain"
              />
            </Link>
            <p className="mt-2 text-[10px] leading-[1.35] text-foreground/85">
              A youth network under the Bhutan Youth Development Fund, advancing
              volunteerism, leadership and civic engagement in Bhutan.
            </p>
            <nav
              aria-label="YDF social media"
              className="mt-4 flex items-center gap-3"
            >
              {socialLinks.map(({ label, href, platform }) => (
                <a
                  key={label}
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={label}
                  className="grid size-5 place-items-center rounded-sm text-foreground transition-colors hover:text-primary-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                >
                  <SocialIcon platform={platform} />
                </a>
              ))}
            </nav>
          </div>

          <nav
            aria-label="Footer navigation"
            className="grid grid-cols-2 gap-8 pt-1 sm:gap-12"
          >
            {footerGroups.map((group) => (
              <section
                key={group.title}
                aria-labelledby={`footer-${group.title.toLowerCase().replaceAll(" ", "-")}`}
              >
                <h2
                  id={`footer-${group.title.toLowerCase().replaceAll(" ", "-")}`}
                  className="text-sm font-semibold text-foreground"
                >
                  {group.title}
                </h2>
                <ul className="mt-3 space-y-2">
                  {group.links.map((link) => (
                    <li key={link.label}>
                      {"external" in link && link.external ? (
                        <a
                          href={link.href}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-xs leading-5 text-foreground/90 transition-colors hover:text-primary-text focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                        >
                          {link.label}
                          <ArrowUpRight
                            aria-hidden="true"
                            className="size-3.5"
                          />
                        </a>
                      ) : (
                        <Link
                          href={link.href}
                          className="inline-flex items-center gap-1 text-xs leading-5 text-foreground/90 transition-colors hover:text-primary-text focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                        >
                          {link.label}
                          {"showArrow" in link && link.showArrow ? (
                            <ArrowUpRight
                              aria-hidden="true"
                              className="size-3.5"
                            />
                          ) : null}
                        </Link>
                      )}
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </nav>
        </div>

        <div className="border-t border-foreground/10 pt-4 text-[10px] leading-5 text-foreground/80">
          <p>
            &copy; {new Date().getFullYear()} Bhutan Youth Development Fund
            &middot; Young Volunteers In Action
          </p>
        </div>
      </div>
    </footer>
  )
}
