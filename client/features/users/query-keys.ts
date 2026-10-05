export const userQueryKeys = {
  all: ["users"] as const,
  current: () => [...userQueryKeys.all, "current"] as const,
  managed: () => [...userQueryKeys.all, "managed"] as const,
  detail: (userId: string) => [...userQueryKeys.all, "detail", userId] as const,
}
