import { startNavigation } from "@/lib/navigation-progress"

// Next.js calls this for links, router.push/replace and back/forward.
export function onRouterTransitionStart(url: string) {
  startNavigation(url)
}
