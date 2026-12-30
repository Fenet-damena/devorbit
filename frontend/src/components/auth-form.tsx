"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useRef, useState } from "react";

import { Logo } from "@/components/logo";
import { ApiError, post } from "@/lib/api";

type Field = { name: string; label: string; type: string; autoComplete: string; hint?: string };

// "username" tells password managers that this is the account name.
const EMAIL: Field = { name: "email", label: "Email", type: "email", autoComplete: "username" };

const FORMS = {
  login: {
    title: "Log in",
    sending: "Logging in…",
    aside: "Pick up where you left off.",
    fields: [
      EMAIL,
      { name: "password", label: "Password", type: "password", autoComplete: "current-password" },
    ] as Field[],
    other: { text: "New here?", link: "Create an account", href: "/register" },
  },
  register: {
    title: "Create account",
    sending: "Creating account…",
    aside: "You make the final decision on every change.",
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

const SLOW_AFTER = 5000;

export function AuthForm({ mode }: { mode: keyof typeof FORMS }) {
  const form = FORMS[mode];
  const formRef = useRef<HTMLFormElement>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [sending, setSending] = useState(false);
  const [slow, setSlow] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  // Take people straight to the field they need to fix.
  useEffect(() => {
    if (!error) return;
    const form = formRef.current;
    const field = form?.querySelector("[aria-invalid]") ?? form?.elements.namedItem("password");
    (field as HTMLInputElement | null)?.focus();
  }, [error]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const element = event.currentTarget;
    const data = Object.fromEntries(new FormData(element));
    setSending(true);
    // Hidden again, so the browser doesn't save it as ordinary text.
    setShowPassword(false);
    setError(null);
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER);
    try {
      await post(`auth/${mode}`, data);
      // A full page load, so nothing from an earlier session stays in memory.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/dashboard");
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError("Something went wrong."));
      setSending(false);
      if (mode === "login") (element.elements.namedItem("password") as HTMLInputElement).value = "";
    } finally {
      clearTimeout(timer);
      setSlow(false);
    }
  }

  const hasFieldErrors = form.fields.some((field) => error?.details[field.name]);

  return (
    <div className="grid min-h-dvh grid-rows-[auto_1fr] lg:grid-cols-[2fr_3fr] lg:grid-rows-1">
      <header className="flex flex-col justify-between bg-waiting px-5 py-3 sm:px-8 lg:p-12">
        <div>
          <Logo />
        </div>
        <p className="hidden max-w-sm text-4xl leading-[1.08] font-extrabold tracking-tight text-balance lg:block">
          {form.aside}
        </p>
      </header>

      <main className="px-5 py-10 sm:px-8 lg:flex lg:flex-col lg:justify-center lg:px-20">
        <div className="w-full max-w-md">
          <h1 className="text-4xl font-extrabold tracking-tight">{form.title}</h1>
          <form ref={formRef} method="post" onSubmit={submit} className="mt-8 grid gap-6">
            {form.fields.map((field) => {
              const problems = error?.details[field.name];
              const noteId = `${field.name}-note`;
              const isPassword = field.type === "password";
              return (
                <div key={field.name}>
                  <div className="flex items-end justify-between">
                    <label htmlFor={field.name} className="font-semibold">
                      {field.label}
                    </label>
                    {isPassword && (
                      <button
                        type="button"
                        aria-pressed={showPassword}
                        onClick={() => setShowPassword(!showPassword)}
                        className="link -mr-3 -mb-1 min-h-11 px-3"
                      >
                        {showPassword ? "Hide" : "Show"}
                        <span className="sr-only"> password</span>
                      </button>
                    )}
                  </div>
                  <input
                    id={field.name}
                    name={field.name}
                    type={isPassword && showPassword ? "text" : field.type}
                    autoComplete={field.autoComplete}
                    autoCapitalize={field.type === "text" ? undefined : "none"}
                    spellCheck={false}
                    required={field.name !== "full_name"}
                    aria-invalid={problems ? true : undefined}
                    aria-describedby={problems || field.hint ? noteId : undefined}
                    className="mt-1.5 block h-12 w-full border-2 border-ink bg-white px-3.5 text-lg aria-invalid:border-fail"
                  />
                  {(problems || field.hint) && (
                    <p id={noteId} className={`mt-1.5 ${problems ? "font-semibold text-fail" : "text-quiet"}`}>
                      {problems ? problems.join(" ") : field.hint}
                    </p>
                  )}
                </div>
              );
            })}
            <p role="alert" className="font-semibold text-fail empty:hidden">
              {!hasFieldErrors && error?.message}
            </p>
            <button disabled={sending} className="button button-main w-full text-lg">
              {sending ? form.sending : form.title}
            </button>
            <p role="status" className="text-quiet empty:hidden">
              {slow && "The server is waking up. This can take about a minute, so please keep this page open."}
            </p>
          </form>
          <p className="mt-8">
            {form.other.text}{" "}
            <Link href={form.other.href} className="link font-semibold">
              {form.other.link}
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
