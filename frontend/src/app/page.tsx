import Link from "next/link";

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col justify-center gap-4 px-6">
      <h1 className="text-4xl font-semibold tracking-tight">DevOrbit AI</h1>
      <p className="text-lg opacity-80">
        Connect a Python repository, describe a bug, and review a tested fix before anything
        changes.
      </p>
      <p className="text-sm opacity-70">In development. AI features are not available yet.</p>
      <div className="mt-2 flex gap-3">
        <Link href="/register" className="rounded-md bg-foreground px-4 py-2 font-medium text-background">
          Create account
        </Link>
        <Link href="/login" className="rounded-md border border-current/30 px-4 py-2 font-medium">
          Log in
        </Link>
      </div>
    </main>
  );
}
