"use client";

import { type FormEvent, useState } from "react";

import { ApiError, post } from "@/lib/api";
import type { SearchResult } from "@/lib/types";
import { useSlow, WAKING_UP } from "@/lib/use-slow";

type Answer = { question: string; results: SearchResult[]; by_meaning: boolean };

const KIND = { module: "Top of the file", class: "Class", function: "Function", method: "Method" };

export function CodeSearch({ projectId, byMeaning }: { projectId: number; byMeaning: boolean }) {
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState("");
  const [searching, setSearching] = useState(false);
  const slow = useSlow(searching);

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = String(new FormData(event.currentTarget).get("question")).trim();
    if (!question) return;
    setSearching(true);
    setError("");
    try {
      const path = `repositories/${projectId}/search`;
      const found = await post<Omit<Answer, "question">>(path, { question });
      setAnswer({ question, ...found });
    } catch (caught) {
      setError((caught as ApiError).message);
    } finally {
      setSearching(false);
    }
  }

  return (
    <>
      <form onSubmit={search} role="search" className="mt-8">
        <label htmlFor="question" className="text-lg font-bold">
          What are you looking for?
        </label>
        <p id="question-note" className="mt-1 text-quiet">
          {byMeaning
            ? "Describe the problem in your own words, or name a function. Your question goes to Google's AI, so leave out private details."
            : "Use words that may be in the code, or the name of a function."}
        </p>
        <div className="mt-3 flex flex-col gap-3 sm:flex-row">
          <input
            id="question"
            name="question"
            type="search"
            required
            maxLength={500}
            aria-describedby="question-note"
            className="h-12 min-w-0 flex-1 border-2 border-ink bg-white px-3.5 text-lg"
          />
          <button disabled={searching} className="button button-main sm:w-36">
            {searching ? "Searching…" : "Search code"}
          </button>
        </div>
      </form>

      <p role="alert" className="mt-4 font-semibold text-fail empty:hidden">
        {error}
      </p>
      <p role="status" className="mt-8 text-lg empty:hidden">
        {slow
          ? WAKING_UP
          : answer &&
            (answer.results.length
              ? `Best matches for “${answer.question}”`
              : `Nothing matches “${answer.question}”. Try other words, or part of a function name.`)}
      </p>

      {byMeaning && answer && !answer.by_meaning && !searching && (
        <p className="mt-2 text-quiet">
          The AI is busy or today&apos;s limit is used up, so this search only compared words.
        </p>
      )}

      {answer && answer.results.length > 0 && (
        <ol className="mt-4 grid grid-cols-[minmax(0,1fr)] gap-6">
          {answer.results.map((result) => (
            <ResultItem key={`${result.path}:${result.start_line}:${result.name}`} result={result} />
          ))}
        </ol>
      )}
    </>
  );
}

function ResultItem({ result }: { result: SearchResult }) {
  return (
    <li className="border-2 border-ink">
      <div className="border-b border-line px-4 py-3 sm:px-5">
        <h2 className="text-lg leading-snug font-bold wrap-anywhere">{result.name || result.path}</h2>
        <p className="wrap-anywhere text-quiet">
          {KIND[result.kind]} in{" "}
          <a
            href={result.link}
            target="_blank"
            rel="noreferrer"
            className="link inline-block py-1 text-ink"
          >
            {result.path}, lines {result.start_line} to {result.end_line}
            <span className="sr-only"> (opens GitHub in a new tab)</span>
          </a>
        </p>
        {result.matched.length > 0 && (
          <p className="text-quiet">Words that match: {result.matched.join(", ")}</p>
        )}
      </div>
      <pre
        tabIndex={0}
        role="region"
        aria-label={`Code of ${result.name || result.path}`}
        className="max-h-80 overflow-auto px-4 py-3 font-mono text-[0.8125rem] leading-6 sm:px-5 sm:text-sm sm:leading-6"
      >
        {result.code}
      </pre>
      {result.hidden_lines > 0 && (
        <p className="border-t border-line px-4 py-2 text-quiet sm:px-5">
          {result.hidden_lines} more {result.hidden_lines === 1 ? "line" : "lines"} on GitHub
        </p>
      )}
    </li>
  );
}
