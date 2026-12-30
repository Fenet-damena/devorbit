"use client";

export default function ErrorPage() {
  return (
    <main className="mx-auto max-w-xl px-5 py-24 sm:px-8">
      <h1 className="text-4xl font-extrabold tracking-tight">This page didn&apos;t load</h1>
      <p className="mt-4 text-lg leading-relaxed">
        The server may be waking up, which can take about a minute. Wait a moment, then try again.
      </p>
      <button onClick={() => window.location.reload()} className="button button-main mt-8">
        Try again
      </button>
    </main>
  );
}
