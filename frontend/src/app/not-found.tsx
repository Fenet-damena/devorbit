import type { Metadata } from "next";
import Link from "next/link";

import { Logo } from "@/components/logo";

export const metadata: Metadata = { title: "Page not found | DevOrbit AI" };

export default function NotFound() {
  return (
    <div className="min-h-dvh bg-waiting px-5 py-5 sm:px-8">
      <header>
        <Logo />
      </header>
      <main className="max-w-xl py-16 sm:py-24">
        <h1 className="text-5xl leading-none font-extrabold tracking-tight">
          This page doesn&apos;t exist
        </h1>
        <p className="mt-5 text-lg leading-relaxed">
          The address may be mistyped, or the page may have moved.
        </p>
        <Link href="/" className="button button-main mt-8">
          Go to the home page
        </Link>
      </main>
    </div>
  );
}
