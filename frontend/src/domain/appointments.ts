import { z } from "zod";
import { PartnerKindSchema } from "./partners";

/**
 * An appointment is a REQUEST for a day and a part of the day. The clinic confirms or declines it inside the app and may
 * say why; "expired" is a request nobody answered before its day passed. A clinic sees only the label the patient chose
 * to type, never who they are.
 */
export const SlotSchema = z.enum(["morning", "afternoon", "evening"]);
export type Slot = z.infer<typeof SlotSchema>;

export const AttendanceSchema = z.enum(["came", "no_show"]);
export type Attendance = z.infer<typeof AttendanceSchema>;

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
  /** Marked by the clinic once the day has come. */
  attendance: AttendanceSchema.optional(),
  createdAt: z.string().min(1),
});
export type ClinicAppointment = z.infer<typeof ClinicAppointmentSchema>;

/** How many requests a clinic takes for one part of one weekday. 0 = Monday ... 6 = Sunday; capacity 0 = closed. */
export const ScheduleRowSchema = z.object({
  weekday: z.number().int().min(0).max(6),
  slot: SlotSchema,
  capacity: z.number().int().min(0).max(200),
});
export type ScheduleRow = z.infer<typeof ScheduleRowSchema>;

/** `custom` is false while the clinic has set nothing: it is then open every day. */
export const ClinicScheduleSchema = z.object({ rows: z.array(ScheduleRowSchema), custom: z.boolean() });
export type ClinicSchedule = z.infer<typeof ClinicScheduleSchema>;

/** What a patient may pick: for one day, which parts are open. Never how many are taken. */
export const OpenDaySchema = z.object({
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  morning: z.boolean(),
  afternoon: z.boolean(),
  evening: z.boolean(),
});
export type OpenDay = z.infer<typeof OpenDaySchema>;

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
