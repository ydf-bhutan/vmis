"use client"

import { useQuery } from "@tanstack/react-query"
import { useState } from "react"
import { BadgeCheck, CircleAlert, ShieldCheck } from "lucide-react"

import {
  getCertificateVerification,
  verifyCertificateCid,
} from "@/features/events/api/certificates-api"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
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
  const [cid, setCid] = useState("")
  const [cidResult, setCidResult] = useState<boolean | null>(null)
  const [cidError, setCidError] = useState("")
  const certificate = certificateQuery.data

  async function checkCid() {
    setCidError("")
    setCidResult(null)
    try {
      const result = await verifyCertificateCid(certificateId, cid)
      setCidResult(result.matches)
    } catch {
      setCidError("We could not check that CID. Please try again.")
    }
  }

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
                  <dt className="text-sm text-muted-foreground">Event</dt>
                  <dd className="font-medium">{certificate.event_title}</dd>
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
              <section className="space-y-3 border-t pt-5">
                <div className="flex items-center gap-2 font-medium">
                  <BadgeCheck aria-hidden="true" className="size-4" />
                  Confirm identity with CID (optional)
                </div>
                <p className="text-sm text-muted-foreground">
                  Enter the volunteer’s CID to check it against the protected
                  issuance record. The CID is not shown on this page.
                </p>
                <div className="flex flex-col gap-2 sm:flex-row">
                  <Input
                    autoComplete="off"
                    inputMode="numeric"
                    maxLength={20}
                    onChange={(event) =>
                      setCid(event.target.value.replace(/\D/g, ""))
                    }
                    placeholder="Enter CID"
                    value={cid}
                  />
                  <Button disabled={cid.length < 7} onClick={checkCid}>
                    Check CID
                  </Button>
                </div>
                {cidResult !== null && (
                  <p role="status" className="text-sm font-medium">
                    {cidResult
                      ? "CID matches the certificate record."
                      : "CID does not match the certificate record."}
                  </p>
                )}
                {cidError && (
                  <p role="alert" className="text-sm text-destructive">
                    {cidError}
                  </p>
                )}
              </section>
            </>
          )}
        </CardContent>
      </Card>
    </main>
  )
}
