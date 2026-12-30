"use client";

import Link from "next/link";
import { type FormEvent, useState } from "react";

import { ApiError, post } from "@/lib/api";

type Field = { name: string; label: string; type: string; autoComplete: string; hint?: string };

const EMAIL: Field = { name: "email", label: "Email", type: "email", autoComplete: "email" };

const FORMS = {
  login: {
    title: "Log in",
    fields: [
      EMAIL,
      {
        name: "password",
        label: "Password",
        type: "password",
        autoComplete: "current-password",
      },
    ] as Field[],
    other: { text: "New here?", link: "Create an account", href: "/register" },
  },
  register: {
    title: "Create account",
    fields: [
      { name: "full_name", label: "Name (optional)", type: "text", autoComplete: "name" },
      EMAIL,
      {
        name: "password",
        label: "Password",
        type: "password",
        autoComplete: "new-password",
        hint: "At least 10 characters. Avoid common passwords.",
      },
    ] as Field[],
    other: { text: "Already have an account?", link: "Log in", href: "/login" },
  },
};

export function AuthForm({ mode }: { mode: keyof typeof FORMS }) {
  const form = FORMS[mode];
  const [error, setError] = useState<ApiError | null>(null);
  const [sending, setSending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSending(true);
    setError(null);
    try {
      await post(`auth/${mode}`, Object.fromEntries(new FormData(event.currentTarget)));
      // A full page load, so nothing from an earlier session stays in memory.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/dashboard");
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError("Something went wrong."));
      setSending(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-center gap-6 px-6">
      <h1 className="text-3xl font-semibold tracking-tight">{form.title}</h1>
      <form method="post" onSubmit={submit} className="flex flex-col gap-4">
        {form.fields.map((field) => {
          const problems = error?.details[field.name];
          const describedBy = `${field.name}-note`;
          return (
            <div key={field.name} className="flex flex-col gap-1">
              <label htmlFor={field.name} className="text-sm font-medium">
                {field.label}
              </label>
              <input
                id={field.name}
                name={field.name}
                type={field.type}
                autoComplete={field.autoComplete}
                required={field.name !== "full_name"}
                aria-invalid={problems ? true : undefined}
                aria-describedby={problems || field.hint ? describedBy : undefined}
                className="rounded-md border border-current/30 bg-transparent px-3 py-2"
              />
              {(problems || field.hint) && (
                <p
                  id={describedBy}
                  className={problems ? "text-sm text-red-700 dark:text-red-400" : "text-sm opacity-70"}
                >
                  {problems ? problems.join(" ") : field.hint}
                </p>
              )}
            </div>
          );
        })}
        <p role="alert" className="text-sm text-red-700 empty:hidden dark:text-red-400">
          {error?.message}
        </p>
        <button
          disabled={sending}
          className="rounded-md bg-foreground px-4 py-2 font-medium text-background disabled:opacity-60"
        >
          {sending ? "Please wait…" : form.title}
        </button>
      </form>
      <p className="text-sm">
        {form.other.text}{" "}
        <Link href={form.other.href} className="underline underline-offset-4">
          {form.other.link}
        </Link>
      </p>
    </main>
  );
}
