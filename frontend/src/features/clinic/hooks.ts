"use client";

import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";

/** The clinics this account belongs to: empty for almost everyone, so the clinic screens stay out of sight. */
export const useMyClinics = () => useQuery("my-clinics", () => api.getMyClinics());
export const useClinicStats = (partnerId: string) => useQuery(`clinic-stats:${partnerId}`, () => api.getClinicStats(partnerId));
export const useClinicInbox = (partnerId: string) => useQuery(`clinic-inbox:${partnerId}`, () => api.getClinicInbox(partnerId));
export const useClinicBilling = (partnerId: string) => useQuery(`clinic-billing:${partnerId}`, () => api.getClinicBilling(partnerId));
