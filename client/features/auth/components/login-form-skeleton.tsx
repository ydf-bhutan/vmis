import { Skeleton } from "@/components/ui/skeleton"

export function LoginFormSkeleton() {
  return (
    <div aria-busy="true" className="space-y-5">
      <span role="status" className="sr-only">
        Preparing sign-in…
      </span>
      {["Email", "Password"].map((label) => (
        <div key={label} className="space-y-2">
          <p className="text-sm font-medium">{label}</p>
          <Skeleton className="h-8 w-full" />
        </div>
      ))}
      <Skeleton className="h-8 w-full" />
      <Skeleton className="mx-auto mt-6 h-5 w-44 max-w-full" />
    </div>
  )
}
