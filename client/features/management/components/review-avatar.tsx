"use client"

import { useQuery } from "@tanstack/react-query"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { userInitials } from "@/features/users/lib/user-identity"
import { ApiError } from "@/lib/api/http"
import { getReviewAvatar } from "../api/management-api"
import { validateDownloadUrl } from "../lib/workflow"

export function ReviewAvatar({
  name,
  fileId,
  path,
  size = "default",
  className,
}: {
  name: string
  fileId?: string | null
  path: string
  size?: "default" | "lg"
  className?: string
}) {
  const viewer = useCurrentUser()
  const avatar = useQuery({
    queryKey: ["management", "review-avatar", viewer.data?.id, path, fileId],
    queryFn: ({ signal }) => getReviewAvatar(path, signal),
    enabled: Boolean(viewer.data?.id && fileId),
    staleTime: 60_000,
    refetchInterval: (query) =>
      query.state.data
        ? Math.max(
            5_000,
            Date.parse(query.state.data.expires_at) - Date.now() - 30_000
          )
        : false,
    retry: (count, error) =>
      count < 1 &&
      !(
        error instanceof ApiError && [401, 403, 404, 409].includes(error.status)
      ),
  })
  let src: string | undefined
  if (!avatar.error && fileId && avatar.data?.file_id === fileId) {
    try {
      src = validateDownloadUrl(avatar.data.download_url)
    } catch {
      /* Use initials for invalid signed URLs. */
    }
  }
  return (
    <Avatar size={size} className={className}>
      {src && (
        <AvatarImage
          src={src}
          alt={`${name}'s avatar`}
          className="object-cover"
          referrerPolicy="no-referrer"
        />
      )}
      <AvatarFallback aria-label={`${name}'s initials`}>
        {userInitials(name) || "VM"}
      </AvatarFallback>
    </Avatar>
  )
}
