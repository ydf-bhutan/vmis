"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import Script from "next/script"
import { Alert, AlertDescription } from "@/components/ui/alert"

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

type Turnstile = {
  render: (
    container: HTMLElement,
    options: {
      sitekey: string
      action: TurnstileAction
      appearance: "always"
      size: "compact" | "flexible"
      theme: "light"
      "response-field": false
      retry: "never"
      callback: (token: string) => void
      "error-callback": (code?: string | number) => void
      "expired-callback": () => void
      "timeout-callback": () => void
      "unsupported-callback": () => void
    }
  ) => string
  remove: (id: string) => void
}

const siteKey = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY?.trim()
const unavailable =
  "The security check could not load. Reload this page and try again."

type Check = {
  action: TurnstileAction
  started: number
  promise: Promise<string>
  cancel: () => void
}

// Leave a margin for network transit and Cloudflare's five-minute lifetime.
const tokenMaxAge = 4 * 60_000

export function useTurnstile(backgroundAction: TurnstileAction | null) {
  const container = useRef<HTMLDivElement>(null)
  const api = useRef<Turnstile | undefined>(undefined)
  const check = useRef<Check | null>(null)
  const activeCancel = useRef<(() => void) | null>(null)
  const widgetId = useRef<string | null>(null)
  const consuming = useRef(false)
  const [ready, setReady] = useState(!siteKey)
  const [loadFailed, setLoadFailed] = useState(false)

  const startCheck = useCallback((action: TurnstileAction): Check => {
    const widget = api.current
    const key = siteKey
    if (!widget || !container.current || !key) throw new Error(unavailable)
    const target = container.current
    if (widgetId.current) widget.remove(widgetId.current)
    widgetId.current = null
    let timer: ReturnType<typeof setTimeout> | undefined
    let cancel = () => {}
    const started = Date.now()
    const stop = () => cancel()
    activeCancel.current = stop
    const promise = (async () => {
      try {
        return await new Promise<string>((resolve, reject) => {
          const fail = () =>
            reject(new Error("Complete the security check and try again."))
          cancel = fail
          timer = setTimeout(fail, 120_000)
          widgetId.current = widget.render(target, {
            sitekey: key,
            action,
            appearance: "always",
            size:
              (target.parentElement?.clientWidth ?? target.clientWidth) >= 300
                ? "flexible"
                : "compact",
            theme: "light",
            "response-field": false,
            retry: "never",
            callback: resolve,
            "error-callback": (code) => {
              if (
                process.env.NODE_ENV === "development" &&
                /^\d{6}$/.test(String(code))
              ) {
                console.warn(`Turnstile widget error ${code}`)
              }
              fail()
            },
            "expired-callback": fail,
            "timeout-callback": fail,
            "unsupported-callback": fail,
          })
        })
      } finally {
        clearTimeout(timer)
        if (activeCancel.current === stop) {
          activeCancel.current = null
        }
      }
    })()
    return { action, started, promise, cancel: stop }
  }, [])

  useEffect(
    () => () => {
      activeCancel.current?.()
      if (widgetId.current) api.current?.remove(widgetId.current)
      widgetId.current = null
    },
    []
  )

  useEffect(() => {
    if (!siteKey || !ready || !backgroundAction || !container.current) return
    const current = startCheck(backgroundAction)
    check.current = current
    // A failed background check is retried when the user submits.
    void current.promise.catch(() => {
      if (check.current === current) check.current = null
    })
    return () => {
      if (check.current === current) check.current = null
      current.cancel()
    }
  }, [backgroundAction, ready, startCheck])

  const getToken = useCallback<GetTurnstileToken>(
    async (action) => {
      if (!siteKey) return undefined
      if (consuming.current)
        throw new Error("A security check is already in progress.")
      consuming.current = true
      try {
        let current = check.current
        if (
          current &&
          (current.action !== action ||
            Date.now() - current.started >= tokenMaxAge)
        ) {
          check.current = null
          current.cancel()
          await current.promise.catch(() => undefined)
          current = null
        }
        if (!current) current = startCheck(action)
        check.current = null
        return await current.promise
      } finally {
        consuming.current = false
      }
    },
    [startCheck]
  )

  const widget = siteKey ? (
    <>
      <link rel="preconnect" href="https://challenges.cloudflare.com" />
      <Script
        src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit"
        onReady={() => {
          api.current = (window as Window & { turnstile?: Turnstile }).turnstile
          setReady(Boolean(api.current))
          setLoadFailed(!api.current)
        }}
        onError={() => setLoadFailed(true)}
      />
      <div ref={container} className="w-full min-w-0" />
      {loadFailed && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{unavailable}</AlertDescription>
        </Alert>
      )}
    </>
  ) : null

  return { ready, getToken, widget }
}
