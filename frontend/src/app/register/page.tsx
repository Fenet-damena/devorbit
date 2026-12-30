import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AuthForm } from "@/components/auth-form";
import { getUser } from "@/lib/session";

export const metadata: Metadata = { title: "Create account | DevOrbit AI" };

export default async function RegisterPage() {
  if (await getUser()) redirect("/dashboard");
  return <AuthForm mode="register" />;
}
