"use client";

import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";

/** The owner's clinic screens. The server answers 404 to anyone who is not the owner, so these never show data to others. */
export const useAdminApplications = () => useQuery("admin-applications", () => api.adminListClinicApplications());
export const useAdminPartners = () => useQuery("admin-partners", () => api.adminListPartners());
