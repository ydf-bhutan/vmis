"use client"

import { useQuery } from "@tanstack/react-query"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { getMyAvatar } from "@/features/account/api/account-api"
import { ApiError } from "@/lib/api/http"
import type { User } from "../types/user"
import { userDisplayName, userInitials } from "../lib/user-identity"

export function UserAvatar({
  user,
  className,
  fallbackClassName,
}: {
  user?: User
  className?: string
  fallbackClassName?: string
}) {
  const name = userDisplayName(user)
  const avatar = useQuery({
    queryKey: ["users", "avatar", user?.id, user?.avatar_file_id],
    queryFn: ({ signal }) => getMyAvatar(signal),
    enabled: Boolean(user?.id && user.avatar_file_id),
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
  if (user?.avatar_file_id && avatar.data?.file_id === user.avatar_file_id) {
    try {
      const url = new URL(avatar.data.download_url)
      if (
        !url.username &&
        !url.password &&
        (url.protocol === "https:" ||
          (process.env.NODE_ENV === "development" && url.protocol === "http:"))
      )
        src = url.toString()
    } catch {
      /* Invalid URLs use the initials fallback. */
    }
  }
  return (
    <Avatar className={className}>
      {src && (
        <AvatarImage
          src={src}
          alt={`${name}'s avatar`}
          className="object-cover"
          referrerPolicy="no-referrer"
        />
      )}
      <AvatarFallback className={fallbackClassName}>
        {userInitials(name) || "VM"}
      </AvatarFallback>
    </Avatar>
  )
}
