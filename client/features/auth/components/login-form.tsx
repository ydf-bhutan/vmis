"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { postLoginPath } from "@/features/auth/lib/login-return"
import { useRouter } from "next/navigation"
import { useQueryClient } from "@tanstack/react-query"
import { refreshAccessToken } from "@/features/auth/api/auth-api"
import { Eye, EyeOff } from "lucide-react"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useLogin } from "@/features/auth/hooks/use-login"
import { AuthenticatorLogin } from "./authenticator-login"
import { useTurnstile } from "./turnstile"
import type { VerificationSession } from "@/features/auth/api/auth-api"
import { EmailVerification } from "@/features/registration/components/email-verification"

const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
})

export function LoginForm() {
  const router = useRouter()
  const turnstile = useTurnstile("login")
  const login = useLogin(turnstile.getToken)
  const queryClient = useQueryClient()
  const [challenge, setChallenge] = useState("")
  const [showPassword, setShowPassword] = useState(false)
  const [validationError, setValidationError] = useState("")
  const [verification, setVerification] = useState<VerificationSession | null>(
    null
  )

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!turnstile.ready || login.isPending) return

    const formData = new FormData(event.currentTarget)
    const email = String(formData.get("email") ?? "").trim()
    const password = String(formData.get("password") ?? "")
    const validation = loginSchema.safeParse({ email, password })
    if (!validation.success) {
      setValidationError(
        validation.error.issues[0]?.message ?? "Check your login details."
      )
      return
    }
    setValidationError("")

    try {
      const requested = new URLSearchParams(window.location.search).get(
        "application"
      )
      const registrationIntent =
        requested === "cluster" || requested === "dzongkhag"
          ? requested
          : "volunteer"
      const result = await login.mutateAsync({
        email,
        password,
        registrationIntent,
      })
      if (result && "challengeToken" in result) {
        setChallenge(result.challengeToken)
        return
      }
      if (result?.verificationRequired) {
        setVerification(result)
        return
      }
      router.replace(postLoginPath())
    } catch {
      // The mutation renders the API error below the password field.
    }
  }

  if (challenge)
    return (
      <AuthenticatorLogin ticket={challenge} onBack={() => setChallenge("")} />
    )

  if (verification)
    return (
      <EmailVerification
        email={verification.email}
        verificationToken={verification.verification_token}
        onVerified={async () => {
          await refreshAccessToken()
          await queryClient.cancelQueries()
          queryClient.removeQueries()
          router.replace(postLoginPath())
        }}
      />
    )

  return (
    <div className="w-full">
      <form
        onSubmit={handleSubmit}
        noValidate
        aria-busy={login.isPending}
        className="flex flex-col gap-5"
      >
        <div className="flex flex-col gap-2">
          <Label
            htmlFor="email"
            className="text-xs font-medium text-foreground"
          >
            Email
          </Label>
          <Input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            placeholder="m@example.com"
            disabled={login.isPending}
            className="border-input bg-background/40 px-2 text-xs shadow-none placeholder:text-muted-foreground focus-visible:bg-card/75"
          />
        </div>

        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between gap-3">
            <Label
              htmlFor="password"
              className="text-xs font-medium text-foreground"
            >
              Password
            </Label>
            <Link
              href="/forgot-password"
              className="text-xs font-medium text-foreground transition-colors hover:text-primary-text focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              Forgot password?
            </Link>
          </div>
          <div className="relative">
            <Input
              id="password"
              name="password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              disabled={login.isPending}
              className="border-input bg-background/40 px-2 pr-11 text-xs shadow-none focus-visible:bg-card/75"
            />
            <Button
              variant="ghost"
              size="icon"
              type="button"
              aria-label={showPassword ? "Hide password" : "Show password"}
              aria-pressed={showPassword}
              aria-controls="password"
              title={showPassword ? "Hide password" : "Show password"}
              disabled={login.isPending}
              onClick={() => setShowPassword((visible) => !visible)}
              className="absolute inset-y-0 right-0 z-10 flex items-center justify-center text-foreground transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring disabled:pointer-events-none disabled:opacity-50"
            >
              {showPassword ? (
                <EyeOff
                  aria-hidden="true"
                  className="size-[18px] stroke-[2.25]"
                />
              ) : (
                <Eye aria-hidden="true" className="size-[18px] stroke-[2.25]" />
              )}
            </Button>
          </div>
        </div>

        {validationError ? (
          <p role="alert" className="text-xs text-error-foreground">
            {validationError}
          </p>
        ) : null}
        {login.isError ? (
          <p role="alert" className="text-xs text-error-foreground">
            {login.error.message}
          </p>
        ) : null}

        {turnstile.widget}
        <Button
          type="submit"
          loading={login.isPending}
          disabled={login.isPending || !turnstile.ready}
          className="w-full bg-primary-button text-xs font-medium text-primary-button-foreground hover:bg-primary-button-hover"
        >
          {login.isPending ? "Signing in..." : "Login"}
        </Button>
      </form>

      <p className="mt-5 text-center text-xs text-muted-foreground">
        Don&apos;t have an account?{" "}
        <Link
          href="/register"
          className="text-muted-foreground underline underline-offset-2 transition-colors hover:text-foreground focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        >
          Sign up
        </Link>
      </p>
    </div>
  )
}
