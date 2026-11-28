let accessToken: string | null = null
let revision = 0

export function getSessionRevision(): number {
  return revision
}

export function getAccessToken(): string | null {
  return accessToken
}

export function setAccessToken(token: string): void {
  revision += 1
  accessToken = token
}

export function clearAccessToken(): void {
  revision += 1
  accessToken = null
}
