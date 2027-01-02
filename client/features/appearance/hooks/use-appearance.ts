"use client"

import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import type { User } from "@/features/users/types/user"
import { saveAppearance } from "../api/appearance-api"
import { defaultAppearance, type Appearance } from "../lib/appearance"

const queryKey = userQueryKeys.current()
const mutationKey = ["appearance"]

/** The signed-in account's choices. Changes show at once and save in order. */
export function useAppearance() {
  const client = useQueryClient()
  const { data: user } = useCurrentUser()
  const mutation = useMutation({
    mutationKey,
    scope: { id: "appearance" },
    mutationFn: saveAppearance,
    onError: () => {
      toast.error("Your appearance change was not saved. Try again.")
    },
    onSettled: (_data, error) => {
      // Reload only after a failure, once no newer choice is still saving.
      if (error && client.isMutating({ mutationKey }) === 1)
        return client.invalidateQueries({ queryKey })
    },
  })

  function update(change: Partial<Appearance>) {
    const current = client.getQueryData<User>(queryKey)
    if (!current) return
    const next = { ...defaultAppearance, ...current.appearance, ...change }
    // An older response must not undo the choice just made.
    void client.cancelQueries({ queryKey })
    client.setQueryData<User>(queryKey, { ...current, appearance: next })
    mutation.mutate(next)
  }

  return {
    appearance: { ...defaultAppearance, ...user?.appearance },
    ready: Boolean(user),
    update,
  }
}
