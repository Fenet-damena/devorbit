import Link from "next/link";

import { ExampleReview } from "@/components/example-review";
import { Logo } from "@/components/logo";

const PROGRESS = [
  { name: "Accounts", state: "Ready to use" },
  { name: "Search your Python code", state: "Next" },
  { name: "Connect GitHub", state: "Planned" },
  { name: "Write and test fixes", state: "Planned" },
  { name: "Approve or reject", state: "Planned" },
];

export default function Home() {
  return (
    <>
      <div className="bg-waiting lg:bg-linear-to-b lg:from-waiting lg:from-[calc(100%-6rem)] lg:to-white lg:to-[calc(100%-6rem)]">
        <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5 sm:px-8">
          <Logo />
          <Link href="/login" className="link inline-flex min-h-11 items-center font-semibold">
            Log in
          </Link>
        </header>
        <main className="mx-auto grid max-w-6xl grid-cols-[minmax(0,1fr)] gap-10 px-5 pt-8 pb-12 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,33rem)] lg:gap-16 lg:pt-14 lg:pb-16">
          <div>
            <h1 className="text-[clamp(2.75rem,7vw,5rem)] leading-[0.98] font-extrabold tracking-[-0.035em]">
              Nothing merges until you say so
            </h1>
            <p className="mt-6 max-w-[34rem] text-lg leading-relaxed sm:text-xl sm:leading-relaxed">
              Describe a bug in your Python project. DevOrbit will find the code, write a fix and
              run your tests. Then it stops and waits for you.
            </p>
            <Link href="/register" className="button button-main mt-8">
              Create account
            </Link>
            <p className="mt-4">Still being built. You can try a review here now.</p>
          </div>
          <ExampleReview />
        </main>
      </div>

      <section className="mx-auto max-w-6xl px-5 py-14 sm:px-8 lg:py-20" aria-labelledby="progress">
        <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,33rem)] lg:gap-16">
          <div>
            <h2 id="progress" className="text-3xl font-extrabold tracking-tight">
              What works today
            </h2>
            <p className="mt-3 max-w-[34rem] text-lg text-quiet">
              DevOrbit is early. Here is what you can use and what comes after it, in order.
            </p>
          </div>
          <ol className="border-t-2 border-ink">
            {PROGRESS.map((step, index) => (
              <li key={step.name} className="flex justify-between gap-6 border-b border-line py-3.5 text-lg">
                <span className="font-semibold">{step.name}</span>
                <span className={index === 0 ? "font-semibold text-pass" : "text-quiet"}>{step.state}</span>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 px-5 py-4 sm:px-8">
          <p className="text-quiet">Built by Fenet Damena</p>
          <a href="https://github.com/Fenet-damena/devorbit" className="link inline-flex min-h-11 items-center">
            Source code on GitHub
          </a>
        </div>
      </footer>
    </>
  );
}
