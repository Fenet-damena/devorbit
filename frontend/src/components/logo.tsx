import Link from "next/link";

/** The gap in the ring is where a person steps in. */
export function Logo({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="inline-flex min-h-11 items-center gap-2.5 text-xl font-bold tracking-tight">
      <svg viewBox="0 0 28 28" className="size-7" aria-hidden="true">
        <path d="M20.5 7.5a9.2 9.2 0 1 0 2.7 6.5" fill="none" stroke="currentColor" strokeWidth="3.2" />
        <circle cx="22" cy="8.4" r="3.4" fill="currentColor" />
      </svg>
      DevOrbit
    </Link>
  );
}
