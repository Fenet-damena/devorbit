"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useRef, useState } from "react";

import { ApiError, get, post, remove } from "@/lib/api";
import type { Repository } from "@/lib/types";
import { useSlow, WAKING_UP } from "@/lib/use-slow";

const CHECK_EVERY = 2500;

export function Projects({ initial, usesAi }: { initial: Repository[]; usesAi: boolean }) {
  const [projects, setProjects] = useState(initial);
  const [error, setError] = useState("");
  const [adding, setAdding] = useState(false);
  const slow = useSlow(adding);
  const inputRef = useRef<HTMLInputElement>(null);
  const working = projects.some((project) => project.status === "indexing");

  // Ask again until every project is finished.
  useEffect(() => {
    if (!working) return;
    const timer = setInterval(async () => {
      try {
        setProjects((await get<{ repositories: Repository[] }>("repositories")).repositories);
      } catch {
        // A missed check doesn't matter, because another one follows.
      }
    }, CHECK_EVERY);
    return () => clearInterval(timer);
  }, [working]);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const link = new FormData(form).get("link");
    setAdding(true);
    setError("");
    try {
      const { repository } = await post<{ repository: Repository }>("repositories", { link });
      setProjects((current) => [repository, ...current]);
      form.reset();
    } catch (caught) {
      const problem = caught as ApiError;
      setError(problem.details?.link?.join(" ") ?? problem.message);
      inputRef.current?.focus();
    } finally {
      setAdding(false);
    }
  }

  function replace(changed: Repository) {
    setProjects((current) => current.map((item) => (item.id === changed.id ? changed : item)));
  }

  function forget(id: number) {
    setProjects((current) => current.filter((item) => item.id !== id));
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] lg:gap-16">
      <section aria-labelledby="projects">
        <h1 id="projects" className="text-4xl font-extrabold tracking-tight sm:text-5xl">
          Your projects
        </h1>
        {projects.length === 0 ? (
          <p className="mt-5 max-w-[34rem] text-lg leading-relaxed">
            Add a public Python project from GitHub, then ask questions about its code. You can have
            up to three.
          </p>
        ) : (
          <ul className="mt-8 border-t-2 border-ink">
            {projects.map((project) => (
              <ProjectRow key={project.id} project={project} onChange={replace} onRemove={forget} />
            ))}
          </ul>
        )}
      </section>

      <form onSubmit={add} className="border-2 border-ink p-5 sm:p-6 lg:mt-2">
        <label htmlFor="link" className="text-lg font-bold">
          Add a project
        </label>
        <p id="link-note" className="mt-1 text-quiet">
          Paste the GitHub link of a public project, such as{" "}
          <span className="wrap-anywhere">github.com/encode/starlette</span>
        </p>
        <input
          ref={inputRef}
          id="link"
          name="link"
          required
          maxLength={300}
          autoCapitalize="none"
          autoComplete="off"
          spellCheck={false}
          inputMode="url"
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? "link-error" : usesAi ? "link-note link-privacy" : "link-note"}
          className="mt-4 block h-12 w-full border-2 border-ink bg-white px-3.5 text-lg aria-invalid:border-fail"
        />
        {usesAi && (
          <p id="link-privacy" className="mt-3 text-quiet">
            DevOrbit sends the code to Google&apos;s AI, and Google may use it. That&apos;s why only
            public projects work.
          </p>
        )}
        <p id="link-error" role="alert" className="mt-2 font-semibold text-fail empty:hidden">
          {error}
        </p>
        <button disabled={adding} className="button button-main mt-4 w-full">
          {adding ? "Adding project…" : "Add project"}
        </button>
        <p role="status" className="mt-3 text-quiet empty:hidden">
          {slow && WAKING_UP}
        </p>
      </form>
    </div>
  );
}

function ProjectRow({
  project,
  onChange,
  onRemove,
}: {
  project: Repository;
  onChange: (project: Repository) => void;
  onRemove: (id: number) => void;
}) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (caught) {
      setError((caught as Error).message);
      setBusy(false);
    }
  }

  const tryAgain = () =>
    run(async () => {
      const path = `repositories/${project.id}/index`;
      onChange((await post<{ repository: Repository }>(path)).repository);
      setBusy(false);
    });

  const removeProject = () =>
    run(async () => {
      await remove(`repositories/${project.id}`);
      onRemove(project.id);
    });

  return (
    <li className="border-b border-line py-5">
      <div className="flex flex-wrap items-center justify-between gap-x-6">
        <h2 className="text-xl font-bold wrap-anywhere">
          {project.status === "ready" ? (
            <Link href={`/projects/${project.id}`} className="link inline-flex min-h-11 items-center">
              {project.full_name}
            </Link>
          ) : (
            project.full_name
          )}
        </h2>
        {confirming ? (
          <div className="flex items-center gap-2">
            <button onClick={removeProject} disabled={busy} className="link min-h-11 px-2 font-semibold text-fail">
              {busy ? "Removing…" : "Yes, remove"}
            </button>
            <button onClick={() => setConfirming(false)} disabled={busy} className="link min-h-11 px-2">
              Keep it
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-2">
            {project.status === "failed" && (
              <button onClick={tryAgain} disabled={busy} className="link min-h-11 px-2 font-semibold">
                Try again
              </button>
            )}
            <button onClick={() => setConfirming(true)} className="link min-h-11 px-2">
              Remove<span className="sr-only"> {project.full_name}</span>
            </button>
          </div>
        )}
      </div>
      <p role="status" className={project.status === "failed" ? "text-fail" : "text-quiet"}>
        {project.status === "indexing" && "Reading the code. This usually takes less than a minute."}
        {project.status === "ready" &&
          `Ready to search. ${project.file_count} Python ${project.file_count === 1 ? "file" : "files"}.`}
        {project.status === "failed" && project.problem}
      </p>
      <p role="alert" className="mt-1 font-semibold text-fail empty:hidden">
        {error}
      </p>
    </li>
  );
}
