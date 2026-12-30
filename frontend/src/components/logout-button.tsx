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
      <p role="alert" className="font-semibold text-fail empty:hidden">
        {state === "failed" && "You're still logged in. Please try again."}
      </p>
      <button
        onClick={logout}
        disabled={state === "sending"}
        className="link min-h-11 font-semibold disabled:opacity-65"
      >
        {state === "sending" ? "Logging out…" : "Log out"}
      </button>
    </div>
  );
}
