import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { LogoutButton } from "@/components/logout-button";
import { getUser } from "@/lib/session";

export const metadata: Metadata = { title: "Dashboard | DevOrbit AI" };

export default async function DashboardPage() {
  const user = await getUser();
  if (!user) redirect("/login");

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-10 px-6 py-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <p className="font-semibold">DevOrbit AI</p>
        <LogoutButton />
      </header>
      <section className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-tight">
          Welcome{user.full_name && `, ${user.full_name}`}
        </h1>
        <p className="opacity-80">You&apos;re logged in as {user.email}.</p>
      </section>
      <section className="rounded-md border border-current/20 p-6">
        <h2 className="font-medium">No repositories yet</h2>
        <p className="mt-1 text-sm opacity-80">
          Connecting a repository isn&apos;t available yet. Code search is being built first.
        </p>
      </section>
    </main>
  );
}
