"use client";

import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";

/** This account's own appointment requests and the clinics' answers. */
export const useMyAppointments = () => useQuery("my-appointments", () => api.getMyAppointments());
/** A clinic's requests, waiting ones first (members only). */
export const useClinicAppointments = (partnerId: string) =>
  useQuery(`clinic-appointments:${partnerId}`, () => api.getClinicAppointments(partnerId));
/** This account's latest application to register a clinic. */
export const useMyClinicApplication = () => useQuery("my-clinic-application", () => api.getMyClinicApplication());
/** When a clinic takes requests (members only). */
export const useClinicSchedule = (partnerId: string) =>
  useQuery(`clinic-schedule:${partnerId}`, () => api.getClinicSchedule(partnerId));
