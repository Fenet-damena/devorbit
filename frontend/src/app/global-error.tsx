"use client";

import "./globals.css";
import ErrorPage from "./error";

/** Shown if the whole site fails to load, so it brings its own page. */
export default function GlobalError() {
  return (
    <html lang="en">
      <body>
        <title>Something went wrong | DevOrbit AI</title>
        <ErrorPage />
      </body>
    </html>
  );
}
