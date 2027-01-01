import { useEffect, useState } from "react";

const SLOW_AFTER = 5000;

/** True when something has been busy for a while, so the page can explain the wait. */
export function useSlow(busy: boolean): boolean {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (!busy) return;
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER);
    return () => {
      clearTimeout(timer);
      setSlow(false);
    };
  }, [busy]);

  return slow;
}

export const WAKING_UP =
  "The server is waking up. This can take about a minute, so please keep this page open.";
