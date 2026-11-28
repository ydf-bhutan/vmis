"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import Script from "next/script"
import { Alert, AlertDescription } from "@/components/ui/alert"

type TurnstileAction =
  "signup" | "login" | "verification_session" | "email_code"
export type GetTurnstileToken = (
  action: TurnstileAction
) => Promise<string | undefined>

type Turnstile = {
  render: (
    container: HTMLElement,
    options: {
      sitekey: string
      action: TurnstileAction
      appearance: "interaction-only"
      size: "compact" | "flexible"
      theme: "light"
      "response-field": false
      retry: "never"
      callback: (token: string) => void
      "error-callback": () => void
      "expired-callback": () => void
      "timeout-callback": () => void
      "unsupported-callback": () => void
      "before-interactive-callback": () => void
      "after-interactive-callback": () => void
    }
  ) => string
  remove: (id: string) => void
}

const siteKey = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY?.trim()
const unavailable =
  "The security check could not load. Reload this page and try again."

export function useTurnstile() {
  const container = useRef<HTMLDivElement>(null)
  const api = useRef<Turnstile | undefined>(undefined)
  const cancel = useRef<(() => void) | null>(null)
  const [ready, setReady] = useState(!siteKey)
  const [loadFailed, setLoadFailed] = useState(false)
  const [interactive, setInteractive] = useState(false)

  useEffect(() => () => cancel.current?.(), [])

  const getToken = useCallback<GetTurnstileToken>(async (action) => {
    if (!siteKey) return undefined
    const widget = api.current
    if (!widget || !container.current) throw new Error(unavailable)
    const target = container.current
    if (cancel.current)
      throw new Error("A security check is already in progress.")
    let id: string | undefined
    let timer: ReturnType<typeof setTimeout> | undefined
    try {
      return await new Promise<string>((resolve, reject) => {
        const fail = () =>
          reject(new Error("Complete the security check and try again."))
        cancel.current = fail
        timer = setTimeout(fail, 120_000)
        id = widget.render(target, {
          sitekey: siteKey,
          action,
          appearance: "interaction-only",
          size:
            (target.parentElement?.clientWidth ?? target.clientWidth) >= 300
              ? "flexible"
              : "compact",
          theme: "light",
          "response-field": false,
          retry: "never",
          callback: resolve,
          "error-callback": fail,
          "expired-callback": fail,
          "timeout-callback": fail,
          "unsupported-callback": fail,
          "before-interactive-callback": () => setInteractive(true),
          "after-interactive-callback": () => setInteractive(false),
        })
      })
    } finally {
      clearTimeout(timer)
      cancel.current = null
      if (id) widget.remove(id)
      setInteractive(false)
    }
  }, [])

  const widget = siteKey ? (
    <>
      <Script
        src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit"
        onReady={() => {
          api.current = (window as Window & { turnstile?: Turnstile }).turnstile
          setReady(Boolean(api.current))
          setLoadFailed(!api.current)
        }}
        onError={() => setLoadFailed(true)}
      />
      <div
        ref={container}
        className={interactive ? "w-full min-w-0" : "hidden"}
      />
      {loadFailed && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{unavailable}</AlertDescription>
        </Alert>
      )}
    </>
  ) : null

  return { ready, getToken, widget }
}
