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

// Rotation belongs to the same session. Explicit sign-in and sign-out advance
// the revision so requests from the previous account cannot be replayed.
export function updateSessionAccessToken(
  expectedRevision: number,
  token: string | null
): void {
  if (revision === expectedRevision) accessToken = token
}
