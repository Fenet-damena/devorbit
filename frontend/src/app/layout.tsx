import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DevOrbit AI",
  description: "Describe a bug in a Python project. Review a tested fix. Nothing changes without you.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="antialiased">
      <body>{children}</body>
    </html>
  );
}
