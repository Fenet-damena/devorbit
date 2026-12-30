"use client";

export default function ErrorPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-center gap-4 px-6">
      <h1 className="text-2xl font-semibold">Something went wrong</h1>
      <p>We couldn&apos;t load this page. Please try again in a moment.</p>
      <button
        onClick={() => window.location.reload()}
        className="self-start rounded-md bg-foreground px-4 py-2 text-background"
      >
        Try again
      </button>
    </main>
  );
}
