import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { ExampleReview } from "@/components/example-review";
import { Logo } from "@/components/logo";
import { LogoutButton } from "@/components/logout-button";
import { getUser } from "@/lib/session";

export const metadata: Metadata = { title: "Dashboard | DevOrbit AI" };

export default async function DashboardPage() {
  const user = await getUser();
  if (!user) redirect("/login");

  return (
    <>
      <header className="border-b-2 border-ink">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-1 px-5 py-4 sm:px-8">
          <Logo href="/dashboard" />
          <div className="flex min-w-0 items-center gap-6">
            <span className="hidden truncate text-quiet sm:block">{user.email}</span>
            <LogoutButton />
          </div>
        </div>
      </header>
      <main className="mx-auto grid max-w-6xl grid-cols-[minmax(0,1fr)] items-start gap-10 px-5 py-10 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,33rem)] lg:gap-16 lg:py-16">
        <div>
          <h1 className="text-4xl font-extrabold tracking-tight wrap-anywhere sm:text-5xl">
            {user.full_name ? `Hello, ${user.full_name}` : "Hello"}
          </h1>
          <p className="mt-5 max-w-[34rem] text-lg leading-relaxed">
            Your repositories and fixes will appear here. You can&apos;t connect a repository yet,
            because code search is being built first.
          </p>
          <p className="mt-4 max-w-[34rem] text-lg leading-relaxed">
            Until then, use the example to see how you&apos;ll review a fix.
          </p>
        </div>
        <ExampleReview />
      </main>
    </>
  );
}
