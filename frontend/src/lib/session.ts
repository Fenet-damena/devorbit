import "server-only";

import { cookies } from "next/headers";

import type { User } from "./types";

/** The logged-in user, or null. Asks the API every time, so the answer is never shared or stale. */
export async function getUser(): Promise<User | null> {
  const session = (await cookies()).get("sessionid");
  if (!session) return null;

  const backendUrl = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
  const response = await fetch(`${backendUrl}/api/v1/auth/me`, {
    cache: "no-store",
    headers: { Cookie: `sessionid=${session.value}` },
  });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error("The API could not check the session.");
  return (await response.json()).data.user;
}
