"use client";

import { useEffect, useState } from "react";
import { shareOrigin } from "./links";

/** Whether a link for another person can be opened from here. False on the server and on first paint, and inside the
 * app unless a public web origin has been configured. */
export function useCanShareLink(): boolean {
  const [ok, setOk] = useState(false);
  useEffect(() => setOk(shareOrigin() !== null), []);
  return ok;
}
