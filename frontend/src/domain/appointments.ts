import { z } from "zod";
import { PartnerKindSchema } from "./partners";

/**
 * An appointment is a REQUEST for a day and a part of the day. The clinic confirms or declines it inside the app and may
 * say why; "expired" is a request nobody answered before its day passed. A clinic sees only the label the patient chose
 * to type, never who they are.
 */
export const SlotSchema = z.enum(["morning", "afternoon", "evening"]);
export type Slot = z.infer<typeof SlotSchema>;

export const AppointmentStatusSchema = z.enum(["requested", "confirmed", "declined", "cancelled", "expired"]);
export type AppointmentStatus = z.infer<typeof AppointmentStatusSchema>;

export const AppointmentSchema = z.object({
  id: z.string().min(1),
  clinicLabel: z.string().min(1),
  clinicPhone: z.string().optional(),
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  slot: SlotSchema,
  status: AppointmentStatusSchema,
  reply: z.string().optional(),
  createdAt: z.string().min(1),
});
export type Appointment = z.infer<typeof AppointmentSchema>;

export const ClinicAppointmentSchema = z.object({
  id: z.string().min(1),
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  slot: SlotSchema,
  patientLabel: z.string().optional(),
  /** True the first time this account has contacted the clinic. */
  isNewPatient: z.boolean(),
  status: AppointmentStatusSchema,
  reply: z.string().optional(),
  /** The case the patient attached; openable from the clinic's inbox. */
  linkId: z.string().optional(),
  createdAt: z.string().min(1),
});
export type ClinicAppointment = z.infer<typeof ClinicAppointmentSchema>;

export const ClinicApplicationSchema = z.object({
  id: z.string().min(1),
  label: z.string().min(1),
  status: z.enum(["pending", "approved", "rejected"]),
  createdAt: z.string().min(1),
});
export type ClinicApplication = z.infer<typeof ClinicApplicationSchema>;

export interface AppointmentRequestInput {
  code: string;
  date: string;
  slot: Slot;
  label?: string;
  caseId?: string;
  runId?: string;
}

export interface ClinicApplicationInput {
  label: string;
  kind: z.infer<typeof PartnerKindSchema>;
  city: string;
  phone: string;
  registrationNo?: string;
}
