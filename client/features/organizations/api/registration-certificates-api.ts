import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"
import { uploadDocument } from "@/features/registration/api/registration-api"

async function privateRequest<T>(
  path: string,
  method = "GET",
  body?: unknown
): Promise<T> {
  return (
    await authenticatedApiRequest<ApiResponse<T>>(`/api/v1${path}`, {
      method,
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    })
  ).data
}

export function uploadRegistrationCertificate(
  file: File,
  ownerId: string
): Promise<string> {
  return uploadDocument(
    file,
    "ORGANIZATION_REGISTRATION_CERTIFICATE",
    ownerId,
    privateRequest
  )
}
