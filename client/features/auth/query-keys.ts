export const authQueryKeys = {
  all: ["auth"] as const,
  login: () => [...authQueryKeys.all, "login"] as const,
}
