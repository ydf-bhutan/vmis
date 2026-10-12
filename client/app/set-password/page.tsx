import { SetPasswordForm } from "@/features/auth/components/set-password-form"

export const metadata = { referrer: "no-referrer" as const }

export default function SetPasswordPage() {
  return (
    <main className="mx-auto flex min-h-[70svh] w-full max-w-md items-center px-5 py-12">
      <SetPasswordForm />
    </main>
  )
}
