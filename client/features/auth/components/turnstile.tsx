"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import { LoaderCircle } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"

type TurnstileAction =
  | "signup"
  | "login"
  | "verification_session"
  | "email_code"
  | "password_recovery"
  | "set_password"
export type GetTurnstileToken = (
  action: TurnstileAction
) => Promise<string | undefined>

type TurnstileApi = {
  render: (
    container: HTMLElement,
    options: {
      sitekey: string
      action: TurnstileAction
      appearance: "always"
      size: "compact" | "flexible"
      theme: "light"
      "response-field": false
      retry: "auto"
      "refresh-expired": "auto"
      "refresh-timeout": "auto"
      callback: (token: string) => void
      "error-callback": (code?: string | number) => boolean
      "expired-callback": () => void
      "before-interactive-callback": () => void
      "after-interactive-callback": () => void
      "unsupported-callback": () => void
    }
  ) => string
  remove: (id: string) => void
}

type Check = {
  action: TurnstileAction
  widgetId?: string
  token?: { value: string; issued: number }
  /** The token was handed to a request, so the next one needs a new check. */
  spent: boolean
  failures: number
}

const siteKey = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY?.trim()
const scriptUrl =
  "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit"
const unavailable =
  "The security check could not load. Check your connection, turn off any blocker for this page, and try again."

// Leave a margin for network transit and Cloudflare's five-minute lifetime.
const tokenMaxAge = 4 * 60_000
const waitLimit = 120_000
const scriptLimit = 20_000
const slowAfter = 5_000
// The widget retries temporary errors itself; stop once it keeps failing.
const maxFailures = 3

function loadedApi() {
  return (window as Window & { turnstile?: TurnstileApi }).turnstile
}

let scriptRequest: Promise<TurnstileApi> | null = null
// next/script remembers a failed download, which would make retrying impossible.
function loadApi(): Promise<TurnstileApi> {
  const loaded = loadedApi()
  if (loaded) return Promise.resolve(loaded)
  scriptRequest ??= new Promise<TurnstileApi>((resolve, reject) => {
    const script = document.createElement("script")
    const fail = () => {
      clearTimeout(timer)
      script.remove()
      scriptRequest = null
      reject(new Error(unavailable))
    }
    const timer = setTimeout(fail, scriptLimit)
    script.src = scriptUrl
    script.async = true
    script.onerror = fail
    script.onload = () => {
      const api = loadedApi()
      if (!api) return fail()
      clearTimeout(timer)
      resolve(api)
    }
    document.head.append(script)
  })
  return scriptRequest
}

/** Setup errors and a wrong device clock do not go away by retrying. */
function permanentError(code: string): string | null {
  if (code === "200100")
    return "The security check failed. Make sure your device’s date and time are correct, then try again."
  if (/^(1101|1102|4000)/.test(code))
    return `The security check is unavailable. Contact support if this continues (code ${code}).`
  return null
}

export function useTurnstile(backgroundAction: TurnstileAction | null) {
  const [api, setApi] = useState<TurnstileApi | null>(null)
  const [container, setContainer] = useState<HTMLDivElement | null>(null)
  const [problem, setProblem] = useState("")
  const [interactive, setInteractive] = useState(false)
  const [waiting, setWaiting] = useState(false)
  const [slow, setSlow] = useState(false)
  const check = useRef<Check | null>(null)
  const waiter = useRef<{
    resolve: (token: string) => void
    reject: (error: Error) => void
  } | null>(null)

  const closeCheck = useCallback(() => {
    const current = check.current
    check.current = null
    if (current?.widgetId) api?.remove(current.widgetId)
  }, [api])

  const startCheck = useCallback(
    (action: TurnstileAction) => {
      if (!api || !container || !siteKey) throw new Error(unavailable)
      closeCheck()
      const current: Check = { action, spent: false, failures: 0 }
      check.current = current
      // A removed widget can still report back; only the current one counts.
      const active = () => check.current === current
      const fail = (message: string) => {
        if (!active()) return
        closeCheck()
        setInteractive(false)
        // A waiting form shows the error itself, next to its submit button.
        if (waiter.current) waiter.current.reject(new Error(message))
        else setProblem(message)
      }
      current.widgetId = api.render(container, {
        sitekey: siteKey,
        action,
        appearance: "always",
        size:
          (container.parentElement?.clientWidth ?? 0) >= 300
            ? "flexible"
            : "compact",
        theme: "light",
        "response-field": false,
        retry: "auto",
        "refresh-expired": "auto",
        "refresh-timeout": "auto",
        callback: (value) => {
          if (!active()) return
          current.failures = 0
          current.spent = Boolean(waiter.current)
          current.token = waiter.current
            ? undefined
            : { value, issued: Date.now() }
          setInteractive(false)
          setProblem("")
          waiter.current?.resolve(value)
        },
        "error-callback": (rawCode) => {
          if (!active()) return true
          const code = /^\d{6}$/.test(String(rawCode)) ? String(rawCode) : ""
          console.warn(`Turnstile widget error ${code || "unknown"}`)
          const permanent = permanentError(code)
          if (permanent) fail(permanent)
          // 1106xx means nobody answered in time; the widget starts again.
          else if (
            !code.startsWith("1106") &&
            ++current.failures >= maxFailures
          )
            fail(
              `The security check could not be completed. Check your connection or try another browser${code ? ` (code ${code})` : ""}.`
            )
          return true
        },
        "expired-callback": () => {
          current.token = undefined
        },
        "before-interactive-callback": () => {
          if (active()) setInteractive(true)
        },
        "after-interactive-callback": () => {
          if (active()) setInteractive(false)
        },
        "unsupported-callback": () =>
          fail(
            "This browser does not support the security check. Update it or use another browser."
          ),
      })
    },
    [api, closeCheck, container]
  )

  const load = useCallback(() => {
    loadApi().then(setApi, () => setProblem(unavailable))
  }, [])

  useEffect(() => {
    if (siteKey) load()
  }, [load])

  useEffect(() => {
    if (!api || !container) return
    if (backgroundAction) startCheck(backgroundAction)
    return () => {
      closeCheck()
      waiter.current?.reject(new Error("The security check was cancelled."))
    }
  }, [api, backgroundAction, closeCheck, container, startCheck])

  const getToken = useCallback<GetTurnstileToken>(
    async (action) => {
      if (!siteKey) return undefined
      if (waiter.current)
        throw new Error("A security check is already in progress.")
      setProblem("")
      const current = check.current
      if (current?.action === action && current.token) {
        const { value, issued } = current.token
        if (Date.now() - issued < tokenMaxAge) {
          current.token = undefined
          current.spent = true
          return value
        }
      }
      // Join an unfinished check for this action instead of restarting it.
      if (current?.action !== action || current.token || current.spent) {
        setInteractive(false)
        startCheck(action)
      }
      let timer: ReturnType<typeof setTimeout> | undefined
      const slowTimer = setTimeout(() => setSlow(true), slowAfter)
      setWaiting(true)
      try {
        return await new Promise<string>((resolve, reject) => {
          waiter.current = { resolve, reject }
          timer = setTimeout(
            () =>
              reject(
                new Error(
                  "The security check timed out. Complete it and try again."
                )
              ),
            waitLimit
          )
        })
      } finally {
        clearTimeout(timer)
        clearTimeout(slowTimer)
        waiter.current = null
        setWaiting(false)
        setSlow(false)
      }
    },
    [startCheck]
  )

  /** Call after a failed request, so the next attempt has a token waiting. */
  const renew = useCallback(() => {
    const current = check.current
    if (!current?.spent || waiter.current) return
    setInteractive(false)
    startCheck(current.action)
  }, [startCheck])

  const widget = siteKey ? (
    <div className="flex flex-col gap-2">
      <link rel="preconnect" href="https://challenges.cloudflare.com" />
      <div className="@container relative w-full min-w-0">
        {/* Matches Cloudflare's box, whose see-through frame covers this once
            it loads. */}
        {backgroundAction && !problem && (
          <div
            aria-hidden="true"
            className="flex h-[140px] w-[150px] items-center gap-2 border border-neutral-300 bg-neutral-50 px-3 text-sm text-neutral-900 @min-[300px]:h-[65px] @min-[300px]:w-full"
          >
            <LoaderCircle className="size-6 shrink-0 animate-spin text-green-700 motion-reduce:animate-none" />
            Verifying...
          </div>
        )}
        <div
          ref={setContainer}
          className={
            backgroundAction && !problem ? "absolute inset-0" : "w-full min-w-0"
          }
        />
      </div>
      <p role="status" className="text-sm text-muted-foreground empty:hidden">
        {waiting && interactive
          ? "Complete the security check above to continue."
          : slow
            ? "Still waiting for the security check. A slow connection can cause this. You will continue automatically when it finishes."
            : ""}
      </p>
      {problem && (
        <Alert variant="destructive">
          <AlertDescription>{problem}</AlertDescription>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="mt-2 w-fit"
            onClick={() => {
              setProblem("")
              if (!api) load()
              else if (backgroundAction) startCheck(backgroundAction)
            }}
          >
            Try again
          </Button>
        </Alert>
      )}
    </div>
  ) : null

  return { ready: !siteKey || Boolean(api), getToken, renew, widget }
}
