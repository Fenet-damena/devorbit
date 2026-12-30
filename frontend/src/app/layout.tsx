import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DevOrbit AI",
  description: "AI help for understanding, fixing and testing Python repositories.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full">{children}</body>
    </html>
  );
}
