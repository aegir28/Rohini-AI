"use client";

import type { Person } from "@/domain/types";
import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";
import { isComplete } from "@/lib/profile/details";

/**
 * The owner's own entry, and whether it still needs age and sex (the one-time "about you" screen). It shares the
 * "people" query with the rest of the app, so saving the details elsewhere updates it. `enabled` waits for sign-in.
 */
export function useSelfProfile(enabled = true): { self: Person | null; loading: boolean; incomplete: boolean } {
  const people = useQuery("people", () => api.listPeople(), { enabled });
  const self = people.data?.people.find((p) => p.isSelf) ?? null;
  return { self, loading: enabled && people.status === "loading" && !people.data, incomplete: self !== null && !isComplete(self) };
}
