import { Logo } from "@/components/logo";
import { LogoutButton } from "@/components/logout-button";

export function AppHeader({ email }: { email: string }) {
  return (
    <header className="border-b-2 border-ink">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-1 px-5 py-4 sm:px-8">
        <Logo href="/dashboard" />
        <div className="flex min-w-0 items-center gap-6">
          <span className="hidden truncate text-quiet sm:block">{email}</span>
          <LogoutButton />
        </div>
      </div>
    </header>
  );
}
