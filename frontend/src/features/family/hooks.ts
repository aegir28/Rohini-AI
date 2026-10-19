"use client";

import { api } from "@/lib/api";
import { invalidateQueries, useQuery } from "@/lib/use-query";

export const usePeople = () => useQuery("people", () => api.listPeople());

const KEY = "sevoai.lastPerson.v1";

/** The person whose case was started last: the default for the next one. A convenience only. */
export function readLastPerson(): string | null {
  try {
    return window.localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export function saveLastPerson(personId: string) {
  try {
    window.localStorage.setItem(KEY, personId);
  } catch {
    /* a convenience only */
  }
}

/** Tell every screen that the family changed. */
export const familyChanged = () => invalidateQueries();
