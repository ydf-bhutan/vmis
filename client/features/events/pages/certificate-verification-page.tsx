"use client"

import { useQuery } from "@tanstack/react-query"
import { CircleAlert, ShieldCheck } from "lucide-react"

import { getCertificateVerification } from "@/features/events/api/certificates-api"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"

export function CertificateVerificationPage({
  certificateId,
}: {
  certificateId: string
}) {
  const certificateQuery = useQuery({
    queryKey: ["public-certificate-verification", certificateId],
    queryFn: ({ signal }) => getCertificateVerification(certificateId, signal),
    enabled: /^[0-9a-f-]{36}$/i.test(certificateId),
  })
  const certificate = certificateQuery.data

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl items-center px-4 py-12">
      <Card className="w-full">
        <CardHeader>
          <CardTitle className="text-xl">Certificate verification</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          {certificateQuery.isLoading ? (
            <div className="space-y-3" aria-label="Loading certificate details">
              <Skeleton className="h-6 w-48" />
              <Skeleton className="h-5 w-full max-w-md" />
              <Skeleton className="h-5 w-36" />
            </div>
          ) : certificateQuery.isError || !certificate ? (
            <Alert variant="destructive">
              <CircleAlert />
              <AlertTitle>Certificate not found</AlertTitle>
              <AlertDescription>
                This verification link is invalid or the certificate is no
                longer available.
              </AlertDescription>
            </Alert>
          ) : (
            <>
              <Alert
                variant={
                  certificate.status === "VALID" ? "default" : "destructive"
                }
              >
                {certificate.status === "VALID" ? (
                  <ShieldCheck />
                ) : (
                  <CircleAlert />
                )}
                <AlertTitle>
                  {certificate.status === "VALID"
                    ? "Valid certificate"
                    : certificate.status === "REVOKED"
                      ? "Certificate revoked"
                      : "Signature could not be verified"}
                </AlertTitle>
                <AlertDescription>
                  {certificate.status === "VALID"
                    ? "This certificate matches an issued VMIS record."
                    : certificate.status === "REVOKED"
                      ? "This certificate was revoked by an authorized event manager."
                      : "The certificate record failed its cryptographic integrity check."}
                </AlertDescription>
              </Alert>
              <dl className="grid gap-4 sm:grid-cols-2">
                <div>
                  <dt className="text-sm text-muted-foreground">Volunteer</dt>
                  <dd className="font-medium">{certificate.volunteer_name}</dd>
                </div>
                <div>
                  <dt className="text-sm text-muted-foreground">
                    {certificate.badge_name ? "Badge earned" : "Event"}
                  </dt>
                  <dd className="font-medium">
                    {certificate.badge_name ?? certificate.event_title}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-muted-foreground">
                    Verified hours
                  </dt>
                  <dd className="font-medium">
                    {certificate.volunteer_hours} hours
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-muted-foreground">
                    Certificate number
                  </dt>
                  <dd className="font-medium">
                    {certificate.certificate_number}
                  </dd>
                </div>
              </dl>
            </>
          )}
        </CardContent>
      </Card>
    </main>
  )
}
