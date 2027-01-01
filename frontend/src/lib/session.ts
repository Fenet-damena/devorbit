import "server-only";

import { cookies } from "next/headers";

import type { User } from "./types";

/** Ask the API as the logged-in person. Returns null when it isn't theirs or doesn't exist. */
export async function getFromApi<T>(path: string): Promise<T | null> {
  const session = (await cookies()).get("sessionid");
  if (!session) return null;

  const backendUrl = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
  const response = await fetch(`${backendUrl}/api/v1/${path}`, {
    cache: "no-store",
    headers: { Cookie: `sessionid=${session.value}` },
  });
  if (response.status === 401 || response.status === 404) return null;
  if (!response.ok) throw new Error("The API could not answer.");
  return (await response.json()).data;
}

/** The logged-in user, or null. Asks the API every time, so the answer is never shared or stale. */
export async function getUser(): Promise<User | null> {
  return (await getFromApi<{ user: User }>("auth/me"))?.user ?? null;
}
