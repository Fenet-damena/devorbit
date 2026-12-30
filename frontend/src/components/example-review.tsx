"use client";

import { useState } from "react";

type Line = { kind: "same" | "removed" | "added"; text: string };
type Test = { name: string; passed: boolean; detail?: string };
type Attempt = { name: string; note: string; lines: Line[]; tests: Test[] };

const before: Line[] = [
  { kind: "same", text: "def page_count(total, per_page):" },
  { kind: "removed", text: "    return total // per_page" },
];

// A real example: these are the results you get if you run this code.
const ATTEMPTS: Attempt[] = [
  {
    name: "First try",
    note: "Always adding a page fixes this bug but breaks two other cases. It goes back for another try.",
    lines: [...before, { kind: "added", text: "    return total // per_page + 1" }],
    tests: [
      { name: "21 results, 10 per page", passed: true },
      { name: "20 results, 10 per page", passed: false, detail: "Expected 2 pages, got 3" },
      { name: "No results", passed: false, detail: "Expected 0 pages, got 1" },
    ],
  },
  {
    name: "Second try",
    note: "Rounding up only when there is a remainder works in every case. Now it waits for you.",
    lines: [...before, { kind: "added", text: "    return (total + per_page - 1) // per_page" }],
    tests: [
      { name: "21 results, 10 per page", passed: true },
      { name: "20 results, 10 per page", passed: true },
      { name: "No results", passed: true },
    ],
  },
];

const LINE_STYLE = {
  same: { mark: " ", label: "", className: "" },
  removed: { mark: "-", label: "Removed: ", className: "bg-fail-soft" },
  added: { mark: "+", label: "Added: ", className: "bg-pass-soft" },
};

const DECISIONS = {
  approved: "You approved it. DevOrbit would now open a pull request with this change.",
  rejected: "You rejected it. The code stays exactly as it was.",
};

export function ExampleReview() {
  const [index, setIndex] = useState(1);
  const [decision, setDecision] = useState<keyof typeof DECISIONS | null>(null);
  const attempt = ATTEMPTS[index];
  const ready = attempt.tests.every((test) => test.passed);

  function show(next: number) {
    setIndex(next);
    setDecision(null);
  }

  return (
    <section aria-labelledby="example-title" className="border-2 border-ink bg-white">
      <header className="border-b-2 border-ink px-5 py-4 sm:px-6">
        <h2 id="example-title" className="text-lg leading-snug font-bold">
          The last page of results is missing
        </h2>
        <p className="mt-1 text-quiet">
          An example bug: 21 results at 10 per page should make 3 pages, but only 2 appear.
        </p>
      </header>

      <div className="flex border-b border-line" role="group" aria-label="Choose a try">
        {ATTEMPTS.map((item, position) => (
          <button
            key={item.name}
            aria-pressed={position === index}
            onClick={() => show(position)}
            className="min-h-12 flex-1 border-b-4 border-transparent px-3 font-semibold text-quiet -outline-offset-4 hover:text-ink aria-pressed:border-ink aria-pressed:text-ink"
          >
            {item.name}
          </button>
        ))}
      </div>

      <div className="overflow-x-auto py-3 font-mono text-[0.8125rem] leading-7 sm:text-sm sm:leading-7" tabIndex={0} role="region" aria-label="Changed code">
        <pre className="w-max min-w-full">
          {attempt.lines.map((line) => {
            const style = LINE_STYLE[line.kind];
            return (
              <span key={line.kind} className={`block px-5 sm:px-6 ${style.className}`}>
                <span className="sr-only">{style.label}</span>
                <span aria-hidden="true">{style.mark} </span>
                {line.text}
              </span>
            );
          })}
        </pre>
      </div>

      <ul className="grid border-t border-line px-5 py-4 sm:px-6">
        {attempt.tests.map((test) => (
          <li key={test.name} className="grid grid-cols-[4.25rem_1fr] py-0.5">
            <span className={`font-bold ${test.passed ? "text-pass" : "text-fail"}`}>
              {test.passed ? "Passed" : "Failed"}
            </span>
            <span>
              {test.name}
              {test.detail && <span className="block text-quiet">{test.detail}</span>}
            </span>
          </li>
        ))}
      </ul>

      <footer
        className={`flex min-h-40 flex-col justify-between gap-4 border-t-2 border-ink px-5 py-4 sm:min-h-34 sm:px-6 ${ready && !decision ? "bg-waiting" : "bg-mist"}`}
      >
        <p role="status">{decision ? DECISIONS[decision] : attempt.note}</p>
        <div className="flex flex-wrap gap-3">
          {decision ? (
            <button onClick={() => setDecision(null)} className="button">
              Decide again
            </button>
          ) : ready ? (
            <>
              <button onClick={() => setDecision("approved")} className="button button-main">
                Approve fix
              </button>
              <button onClick={() => setDecision("rejected")} className="button">
                Reject fix
              </button>
            </>
          ) : (
            <button onClick={() => show(1)} className="button">
              See the second try
            </button>
          )}
        </div>
      </footer>
    </section>
  );
}
