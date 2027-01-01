import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { AppHeader } from "@/components/app-header";
import { CodeSearch } from "@/components/code-search";
import { getFromApi, getUser } from "@/lib/session";
import type { Repository } from "@/lib/types";

export const metadata: Metadata = { title: "Search code | DevOrbit AI" };

export default async function ProjectPage({ params }: PageProps<"/projects/[id]">) {
  const { id } = await params;
  const user = await getUser();
  if (!user) redirect("/login");
  if (!/^\d{1,18}$/.test(id)) notFound();
  const project = (await getFromApi<{ repository: Repository }>(`repositories/${id}`))?.repository;
  if (!project) notFound();
  if (project.status !== "ready") redirect("/dashboard");

  return (
    <>
      <AppHeader email={user.email} />
      <main className="mx-auto max-w-4xl px-5 py-8 sm:px-8 lg:py-12">
        <Link href="/dashboard" className="link inline-flex min-h-11 items-center">
          Your projects
        </Link>
        <h1 className="mt-2 text-4xl font-extrabold tracking-tight wrap-anywhere sm:text-5xl">
          {project.full_name}
        </h1>
        <CodeSearch projectId={project.id} byMeaning={project.by_meaning} />
      </main>
    </>
  );
}
