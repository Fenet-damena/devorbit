"use client";

import { useState } from "react";

import { post } from "@/lib/api";

export function LogoutButton() {
  const [state, setState] = useState<"ready" | "sending" | "failed">("ready");

  async function logout() {
    setState("sending");
    try {
      await post("auth/logout");
      // A full page load clears private pages from memory.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/login");
    } catch {
      setState("failed");
    }
  }

  return (
    <div className="flex items-center gap-3">
      <p role="alert" className="text-sm text-red-700 empty:hidden dark:text-red-400">
        {state === "failed" && "You're still logged in. Please try again."}
      </p>
      <button
        onClick={logout}
        disabled={state === "sending"}
        className="rounded-md border border-current/30 px-3 py-1.5 text-sm disabled:opacity-60"
      >
        Log out
      </button>
    </div>
  );
}
