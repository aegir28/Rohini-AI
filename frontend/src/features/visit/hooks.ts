"use client";

import { useEffect } from "react";
import { visitApi } from "@/lib/api/visit-patient";
import { useQuery, type QueryResult } from "@/lib/use-query";

/** How often an open inbox or bookings page asks again. The inbox is the main notification path; push is only an add-on. */
export const REFRESH_MS = 60_000;

/** Ask again when the person comes back to the app (tab visible again, window focus). */
export function useRefreshOnFocus(reload: () => void): void {
  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === "visible") reload();
    };
    window.addEventListener("focus", reload);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.removeEventListener("focus", reload);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [reload]);
}

/** A query that refreshes on app focus and about every 60 seconds while it is on screen (not only after a mutation). */
export function useLiveQuery<T>(key: string, fn: () => Promise<T>, everyMs: number = REFRESH_MS): QueryResult<T> {
  const q = useQuery(key, fn, { refetchInterval: () => everyMs });
  useRefreshOnFocus(q.reload);
  return q;
}

export const useMyBookings = () => useLiveQuery("visit-bookings", () => visitApi.listBookings());
export const useNotices = () => useLiveQuery("visit-notices", () => visitApi.listNotices());
export const useUnreadCount = () => useLiveQuery("visit-unread", () => visitApi.unreadCount());
export const useShares = () => useQuery("visit-shares", () => visitApi.listShares());
