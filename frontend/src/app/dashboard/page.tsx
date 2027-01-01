import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AppHeader } from "@/components/app-header";
import { Projects } from "@/components/projects";
import { getFromApi, getUser } from "@/lib/session";
import type { Repository } from "@/lib/types";

export const metadata: Metadata = { title: "Your projects | DevOrbit AI" };

export default async function DashboardPage() {
  const user = await getUser();
  if (!user) redirect("/login");
  const data = await getFromApi<{ repositories: Repository[]; uses_ai: boolean }>(
    "repositories",
  );

  return (
    <>
      <AppHeader email={user.email} />
      <main className="mx-auto max-w-6xl px-5 py-10 sm:px-8 lg:py-16">
        <Projects initial={data?.repositories ?? []} usesAi={data?.uses_ai ?? false} />
      </main>
    </>
  );
}
