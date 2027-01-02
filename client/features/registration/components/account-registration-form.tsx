"use client"

import { useRef, useState, type FormEvent, type ReactNode } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { Button } from "@/components/ui/button"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Checkbox } from "@/components/ui/checkbox"
import { Field, FieldError, FieldLabel } from "@/components/ui/field"
import { useTurnstile } from "@/features/auth/components/turnstile"
import { CoordinatorAccount } from "./coordinator-account"
import { EmailVerification } from "./email-verification"
import { RegistrationField } from "./registration-field"
import { initialDraft } from "../data/registration-options"
import { useRegistrationAccount } from "../hooks/use-registration-account"
import { validateAccount } from "../lib/validation"
import type { PersonalDraft } from "../types/registration"
import type { RenderCoordinatorField } from "./coordinator-fields"
import type { CoordinatorKind } from "../types/coordinator-application"
import { registrationDestination } from "../data/registration-paths"

/** Opens in a new tab so a half-filled form is not lost. */
function LegalDocumentLink({
  href,
  children,
}: {
  href: string
  children: ReactNode
}) {
  return (
    <Link
      href={href}
      target="_blank"
      className="font-medium underline underline-offset-4"
    >
      {children}
      <span className="sr-only"> (opens in a new tab)</span>
    </Link>
  )
}

export function AccountRegistrationForm({ kind }: { kind?: CoordinatorKind }) {
  const router = useRouter()
  const turnstile = useTurnstile("signup")
  const session = useRegistrationAccount(turnstile.getToken)
  const [draft, setDraft] = useState<PersonalDraft>(initialDraft)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [accepted, setAccepted] = useState(false)
  const [message, setMessage] = useState("")
  const [busy, setBusy] = useState(false)
  const pending = useRef(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || !turnstile.ready) return
    const problems = validateAccount(draft)
    if (!accepted)
      problems.acceptTerms =
        "Agree to the terms of service and privacy policy to continue."
    setErrors(problems)
    const first = Object.keys(problems)[0]
    if (first) {
      document.getElementById(first)?.focus()
      return
    }
    pending.current = true
    setBusy(true)
    setMessage("")
    try {
      const result = await session.register(
        {
          email: draft.email,
          password: draft.password,
          first_name: draft.firstName.trim(),
          last_name: draft.lastName.trim() || null,
        },
        () =>
          setDraft((current) => ({
            ...current,
            password: "",
            confirmPassword: "",
          })),
        kind ?? "volunteer"
      )
      if (result.account.verified) router.replace(registrationDestination(kind))
    } catch (error) {
      turnstile.renew()
      setMessage(
        error instanceof Error
          ? error.message
          : "Unable to create your account."
      )
    } finally {
      pending.current = false
      setBusy(false)
    }
  }
  const field = (
    name: keyof PersonalDraft,
    label: string,
    options: Parameters<RenderCoordinatorField>[2] = {}
  ) => (
    <RegistrationField
      name={name}
      label={label}
      value={draft[name]}
      error={errors[name]}
      disabled={busy}
      {...options}
      onChange={(key, value) => {
        setDraft((current) => ({ ...current, [key]: value }))
        setErrors((current) => ({ ...current, [key]: "" }))
      }}
    />
  )
  return (
    <div className="w-full space-y-5">
      {session.account ? (
        <EmailVerification
          email={session.account.email}
          verificationToken={session.verificationToken}
          initialChallenge={session.verificationChallenge}
          onVerified={async () => {
            await session.markVerified()
            router.replace(registrationDestination(kind))
          }}
        />
      ) : (
        <form
          noValidate
          aria-busy={busy}
          onSubmit={(event) => void submit(event)}
          className="space-y-5"
        >
          <CoordinatorAccount field={field} />
          <Field data-invalid={Boolean(errors.acceptTerms)}>
            <div className="flex items-start gap-3">
              <Checkbox
                id="acceptTerms"
                className="mt-0.5"
                checked={accepted}
                disabled={busy}
                required
                aria-invalid={Boolean(errors.acceptTerms)}
                aria-describedby={
                  errors.acceptTerms ? "acceptTerms-error" : undefined
                }
                onCheckedChange={(checked) => {
                  setAccepted(checked)
                  setErrors((current) => ({ ...current, acceptTerms: "" }))
                }}
              />
              <FieldLabel
                htmlFor="acceptTerms"
                className="block leading-5 font-normal"
              >
                I agree to the{" "}
                <LegalDocumentLink href="/terms">
                  terms of service
                </LegalDocumentLink>{" "}
                and allow YDF to use my information as described in the{" "}
                <LegalDocumentLink href="/privacy">
                  privacy policy
                </LegalDocumentLink>
                . If I am under 18, my parent or guardian has read them and
                agrees.
              </FieldLabel>
            </div>
            <FieldError id="acceptTerms-error">{errors.acceptTerms}</FieldError>
          </Field>
          {turnstile.widget}
          {message && (
            <Alert variant="destructive" role="alert">
              <AlertDescription>{message}</AlertDescription>
            </Alert>
          )}
          <div className="space-y-3 pt-2">
            <Button
              type="submit"
              disabled={busy || !turnstile.ready}
              className="w-full"
            >
              {busy ? "Creating account…" : "Create account"}
            </Button>
            <div className="flex flex-wrap items-center justify-center gap-1 text-sm text-muted-foreground">
              <span>Already have an account?</span>
              <Button
                nativeButton={false}
                role="link"
                variant="ghost"
                size="sm"
                render={
                  <Link href={kind ? `/login?application=${kind}` : "/login"} />
                }
              >
                Log in
              </Button>
            </div>
          </div>
        </form>
      )}
    </div>
  )
}
