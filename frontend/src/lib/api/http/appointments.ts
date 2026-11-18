import { z } from "zod";
import type { Appointment, ClinicAppointment, ClinicApplication, ClinicSchedule, OpenDay } from "@/domain/appointments";

/** Wire <-> domain for appointment requests. Strict snake_case on the wire; optional means ABSENT, never null. */
const SLOT = z.enum(["morning", "afternoon", "evening"]);
const STATUS = z.enum(["requested", "confirmed", "declined", "cancelled", "expired"]);
const DAY = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);

export const AppointmentListWireSchema = z.strictObject({
  items: z.array(
    z.strictObject({
      id: z.string().min(1),
      clinic_label: z.string().min(1),
      clinic_phone: z.string().optional(),
      date: DAY,
      slot: SLOT,
      status: STATUS,
      reply: z.string().optional(),
      created_at: z.string().min(1),
    }),
  ),
});

export function decodeAppointments(wire: unknown): Appointment[] {
  return AppointmentListWireSchema.parse(wire).items.map((i) => ({
    id: i.id,
    clinicLabel: i.clinic_label,
    clinicPhone: i.clinic_phone,
    date: i.date,
    slot: i.slot,
    status: i.status,
    reply: i.reply,
    createdAt: i.created_at,
  }));
}

export const ClinicAppointmentListWireSchema = z.strictObject({
  items: z.array(
    z.strictObject({
      id: z.string().min(1),
      date: DAY,
      slot: SLOT,
      patient_label: z.string().optional(),
      is_new_patient: z.boolean(),
      status: STATUS,
      reply: z.string().optional(),
      link_id: z.string().optional(),
      attendance: z.enum(["came", "no_show"]).optional(),
      created_at: z.string().min(1),
    }),
  ),
});

export function decodeClinicAppointments(wire: unknown): ClinicAppointment[] {
  return ClinicAppointmentListWireSchema.parse(wire).items.map((i) => ({
    id: i.id,
    date: i.date,
    slot: i.slot,
    patientLabel: i.patient_label,
    isNewPatient: i.is_new_patient,
    status: i.status,
    reply: i.reply,
    linkId: i.link_id,
    attendance: i.attendance,
    createdAt: i.created_at,
  }));
}

export const ClinicScheduleWireSchema = z.strictObject({
  rows: z.array(
    z.strictObject({ weekday: z.number().int().min(0).max(6), slot: SLOT, capacity: z.number().int().min(0).max(200) }),
  ),
  custom: z.boolean(),
});

export function decodeSchedule(wire: unknown): ClinicSchedule {
  return ClinicScheduleWireSchema.parse(wire);
}

export const OpenSlotsWireSchema = z.strictObject({
  days: z.array(z.strictObject({ date: DAY, morning: z.boolean(), afternoon: z.boolean(), evening: z.boolean() })),
});

export function decodeOpenSlots(wire: unknown): OpenDay[] {
  return OpenSlotsWireSchema.parse(wire).days;
}

export const CreatedWireSchema = z.strictObject({ id: z.string().min(1) });

export const ApplicationStateWireSchema = z.strictObject({
  application: z
    .strictObject({
      id: z.string().min(1),
      label: z.string().min(1),
      status: z.enum(["pending", "approved", "rejected"]),
      created_at: z.string().min(1),
    })
    .optional(),
});

export function decodeApplication(wire: unknown): ClinicApplication | null {
  const a = ApplicationStateWireSchema.parse(wire).application;
  return a ? { id: a.id, label: a.label, status: a.status, createdAt: a.created_at } : null;
}
