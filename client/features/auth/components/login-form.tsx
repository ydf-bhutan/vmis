"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { Eye, EyeOff } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useLogin } from "@/features/auth/hooks/use-login"

export function LoginForm() {
  const router = useRouter()
  const login = useLogin()
  const [showPassword, setShowPassword] = useState(false)

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    const formData = new FormData(event.currentTarget)
    const email = String(formData.get("email") ?? "").trim()
    const password = String(formData.get("password") ?? "")

    login.mutate(
      { email, password },
      { onSuccess: () => router.replace("/dashboard") }
    )
  }

  return (
    <div className="w-full">
      <form
        onSubmit={handleSubmit}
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
            required
            disabled={login.isPending}
            className="h-[30px] rounded-[9px] border-input bg-background/40 px-2 text-xs shadow-none placeholder:text-muted-foreground focus-visible:bg-card/75"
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
              required
              disabled={login.isPending}
              className="h-[30px] rounded-[9px] border-input bg-background/40 px-2 pr-9 text-xs shadow-none focus-visible:bg-card/75"
            />
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={showPassword ? "Hide password" : "Show password"}
              aria-pressed={showPassword}
              aria-controls="password"
              disabled={login.isPending}
              onClick={() => setShowPassword((visible) => !visible)}
              className="absolute top-px right-1 size-7 text-muted-foreground transition-colors hover:text-foreground active:translate-y-0 [&_svg]:transition-none"
            >
              {showPassword ? (
                <EyeOff aria-hidden="true" />
              ) : (
                <Eye aria-hidden="true" />
              )}
            </Button>
          </div>
        </div>

        {login.isError ? (
          <p role="alert" className="text-xs text-error-foreground">
            {login.error.message}
          </p>
        ) : null}

        <Button
          type="submit"
          disabled={login.isPending}
          className="h-[38px] w-full rounded-lg bg-primary-button text-xs font-medium text-primary-button-foreground hover:bg-primary-button-hover"
        >
          {login.isPending ? "Signing in..." : "Login"}
        </Button>
      </form>

      <p className="mt-5 text-center text-xs text-muted-foreground">
        Don&apos;t have an account?{" "}
        <Link
          href="/#get-started"
          className="text-muted-foreground underline underline-offset-2 transition-colors hover:text-foreground focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        >
          Sign up
        </Link>
      </p>
    </div>
  )
}
