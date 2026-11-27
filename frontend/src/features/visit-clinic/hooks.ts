"use client";

import { useEffect } from "react";
import type { ClinicBooking, ClinicRole } from "@/domain/visit-clinic";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { useQuery, type QueryResult } from "@/lib/use-query";

/** How often the page asks again while it is open. Push is an extra; this is what makes a new request show up. */
export const POLL_MS = 60_000;

/** Reload when the person comes back to this tab or window. */
export function useRefreshOnFocus(reload: () => void) {
  useEffect(() => {
    const onFocus = () => reload();
    const onVisible = () => {
      if (document.visibilityState === "visible") reload();
    };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [reload]);
}

/** A query that refreshes on focus and about every 60 seconds while the page is open. */
export function useLiveQuery<T>(key: string, fn: () => Promise<T>, enabled = true): QueryResult<T> {
  const q = useQuery(key, fn, { refetchInterval: () => POLL_MS, enabled });
  useRefreshOnFocus(q.reload);
  return q;
}

export const useRoles = () => useQuery("vc-roles", () => visitClinicApi.getRoles());
export const useBookings = (pid: string): QueryResult<ClinicBooking[]> => useLiveQuery(`vc-bookings:${pid}`, () => visitClinicApi.listBookings(pid, { limit: 500 }), Boolean(pid));
export const useSettings = (pid: string) => useQuery(`vc-settings:${pid}`, () => visitClinicApi.getSettings(pid));
export const useAvailability = (pid: string) => useQuery(`vc-availability:${pid}`, () => visitClinicApi.getAvailability(pid));
export const useClosures = (pid: string) => useQuery(`vc-closures:${pid}`, () => visitClinicApi.getClosures(pid));
export const useClinicSlots = (pid: string, enabled = true) => useQuery(`vc-slots:${pid}`, () => visitClinicApi.getClinicSlots(pid, 14), { enabled });
export const useNotices = () => useLiveQuery("vc-notices", () => visitClinicApi.listNotices({ limit: 50 }));
/**
 * The brief the patient saw when they asked (stored by the server with the request). Fetched only while the booking's
 * share is valid (it carries a link id); the request page asks with `open` so the patient's "opened" count moves once.
 */
export const useBrief = (pid: string, booking: { id: string; linkId?: string } | undefined, open = false) =>
  useQuery(`vc-brief:${pid}:${booking?.id ?? "none"}:${booking?.linkId ?? "none"}:${open ? "open" : "card"}`, () => (booking?.linkId ? visitClinicApi.getBrief(pid, booking.id, { open }) : Promise.resolve(null)), { enabled: Boolean(booking?.linkId) });

export function roleFor(roles: { partnerId: string; role: ClinicRole }[] | undefined, pid: string): ClinicRole | undefined {
  return roles?.find((r) => r.partnerId === pid)?.role;
}
