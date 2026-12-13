"use client";

import {
  AlertTriangle,
  CalendarDays,
  ClipboardList,
  FileText,
  ShieldAlert,
} from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  careApi,
  SLOT_LABEL,
  type ClinicAppointment,
  type DoctorBrief,
  type MyClinic,
} from "../lib/care";
import { Btn, Chip, Empty, Header, fmtDate, useToast } from "../ui/kit";
import { DemoBanner } from "../ui/notices";

export const briefHref = (partnerId: string, id: string) =>
  `/clinic/brief?p=${encodeURIComponent(partnerId)}&a=${encodeURIComponent(id)}`;

/** Whether this account belongs to a clinic (the menu shows "Clinic" only then). */
export function useMyClinics(): MyClinic[] | null {
  const [clinics, setClinics] = useState<MyClinic[] | null>(null);
  useEffect(() => {
    careApi()
      .myClinics()
      .then(setClinics)
      .catch(() => setClinics([]));
  }, []);
  return clinics;
}

/** A clinic's appointment requests. Accepting one that carries a report opens the doctor brief straight away. */
export function ClinicScreen() {
  const clinics = useMyClinics();
  const [chosen, setChosen] = useState<string | null>(null);
  const clinic = clinics?.find((c) => c.id === chosen) ?? clinics?.[0] ?? null;
  return (
    <div className="scroll">
      <div className="page col" style={{ gap: 12 }}>
        <DemoBanner />
        {clinics === null ? (
          <p className="muted">Loading…</p>
        ) : !clinic ? (
          <Empty
            icon={<ClipboardList size={30} />}
            title="No clinic on this account"
            body="Clinic members see their patients' appointment requests here. Ask your clinic's administrator to add you."
          />
        ) : (
          <>
            {clinics.length > 1 && (
              <div className="seg" role="group" aria-label="Clinic">
                {clinics.map((c) => (
                  <button
                    type="button"
                    key={c.id}
                    aria-pressed={c.id === clinic.id}
                    onClick={() => setChosen(c.id)}
                  >
                    {c.label}
                  </button>
                ))}
              </div>
            )}
            <p className="muted sm">
              <b>{clinic.label}</b>
              {clinic.accepting ? "" : " · not taking new requests"}
            </p>
            <ClinicAppointments partnerId={clinic.id} />
          </>
        )}
      </div>
    </div>
  );
}

function ClinicAppointments({ partnerId }: { partnerId: string }) {
  const router = useRouter();
  const toast = useToast();
  const [items, setItems] = useState<ClinicAppointment[] | null>(null);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const load = useCallback(() => {
    careApi()
      .clinicAppointments(partnerId)
      .then(setItems)
      .catch(() => setError(true));
  }, [partnerId]);
  useEffect(load, [load]);

  const decide = async (
    a: ClinicAppointment,
    status: "confirmed" | "declined",
  ) => {
    setBusy(a.id);
    try {
      await careApi().decide(partnerId, a.id, status);
      if (status === "confirmed" && a.hasCase) {
        router.push(briefHref(partnerId, a.id));
        return;
      }
      toast(
        status === "confirmed"
          ? "Confirmed. The patient has been told."
          : "Declined. The patient has been told.",
      );
      load();
    } catch {
      toast("That changed in the meantime. Please try again.");
      load();
    } finally {
      setBusy(null);
    }
  };

  if (error)
    return (
      <p role="alert" className="muted">
        We couldn&apos;t load appointments. Please try again.
      </p>
    );
  if (items === null) return <p className="muted">Loading…</p>;
  const waiting = items.filter((a) => a.status === "requested");
  const confirmed = items.filter((a) => a.status === "confirmed");
  if (waiting.length + confirmed.length === 0)
    return (
      <Empty
        icon={<CalendarDays size={30} />}
        title="No requests right now"
        body="New appointment requests from patients appear here."
      />
    );
  return (
    <>
      {waiting.length > 0 && (
        <div className="eyebrow">Waiting for your answer</div>
      )}
      {waiting.map((a) => (
        <section
          key={a.id}
          className="card col"
          style={{ gap: 8 }}
          data-testid="clinic-request"
        >
          <Row a={a} />
          {a.hasCase && (
            <p className="xs muted">
              The patient shared their Rohini report. Accept to read a short
              brief of their records.
            </p>
          )}
          <div className="row wrap" style={{ gap: 8 }}>
            <Btn
              kind="gold"
              small
              disabled={busy === a.id}
              onClick={() => decide(a, "confirmed")}
            >
              Accept
            </Btn>
            <Btn
              kind="ghost"
              small
              disabled={busy === a.id}
              onClick={() => decide(a, "declined")}
            >
              Decline
            </Btn>
          </div>
        </section>
      ))}
      {confirmed.length > 0 && (
        <div className="eyebrow" style={{ marginTop: 8 }}>
          Confirmed
        </div>
      )}
      {confirmed.map((a) => (
        <section
          key={a.id}
          className="card col"
          style={{ gap: 8 }}
          data-testid="clinic-confirmed"
        >
          <Row a={a} />
          {a.hasCase && (
            <Btn
              kind="teal"
              small
              onClick={() => router.push(briefHref(partnerId, a.id))}
            >
              <FileText size={14} /> Patient brief
            </Btn>
          )}
        </section>
      ))}
    </>
  );
}

function Row({ a }: { a: ClinicAppointment }) {
  return (
    <div className="row" style={{ alignItems: "flex-start" }}>
      <div className="grow">
        <h2 className="h3">{a.patientLabel ?? "Patient"}</h2>
        <div className="sm muted">
          {fmtDate(a.date)} · {SLOT_LABEL[a.slot]}
        </div>
      </div>
      {a.isNewPatient && <Chip>New patient</Chip>}
    </div>
  );
}

function Section({
  title,
  items,
  tone,
}: {
  title: string;
  items: string[];
  tone?: "warn";
}) {
  if (items.length === 0) return null;
  return (
    <section className="col" style={{ gap: 4 }} aria-label={title}>
      <div
        className="eyebrow"
        style={tone === "warn" ? { color: "var(--gold)" } : undefined}
      >
        {title}
      </div>
      <ul
        className="col"
        style={{ margin: 0, paddingLeft: 18, gap: 2, listStyle: "disc" }}
      >
        {items.map((t, i) => (
          <li key={i} className="sm">
            {t}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** The doctor brief: one screen, clinical register, no other doctor's or hospital's name. Built without any model call. */
export function BriefScreen() {
  const q = useSearchParams();
  const partnerId = q.get("p") ?? "";
  const id = q.get("a") ?? "";
  const [b, setB] = useState<DoctorBrief | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    careApi()
      .brief(partnerId, id)
      .then(setB)
      .catch(() => setError(true));
  }, [partnerId, id]);

  if (!b) {
    return (
      <div className="grow col" style={{ minHeight: 0 }}>
        <Header title="Patient brief" back="/clinic" />
        <div className="page center muted" style={{ padding: 40 }}>
          {error
            ? "This brief is not available. It opens once you accept the appointment, and closes if the patient takes their report back."
            : "Loading the brief…"}
        </div>
      </div>
    );
  }
  const presenting = [
    ...b.problems,
    ...b.symptoms.map((s) => (b.duration ? `${s} (${b.duration})` : s)),
  ];
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header
        title="Patient brief"
        sub={[
          b.patient,
          b.visit
            ? `${fmtDate(b.visit.date)} · ${SLOT_LABEL[b.visit.slot]}`
            : null,
        ]
          .filter(Boolean)
          .join(" · ")}
        back="/clinic"
      />
      <div className="scroll">
        <div
          className="page col"
          style={{ gap: 14 }}
          data-testid="doctor-brief"
        >
          <DemoBanner />
          {b.urgent && (
            <div
              className="callout danger col"
              role="alert"
              style={{ gap: 4, flexDirection: "column" }}
            >
              <div className="row" style={{ gap: 6, fontWeight: 700 }}>
                <ShieldAlert size={16} /> Warning sign in the records
              </div>
              {b.warningSigns.length > 0 && (
                <span className="sm">{b.warningSigns.join("; ")}</span>
              )}
            </div>
          )}
          {b.referredFor && (
            <p className="sm">
              <b>Referred for:</b> {b.referredFor}
            </p>
          )}
          <div className="card col" style={{ gap: 12 }}>
            <Section title="Presenting" items={presenting} />
            <Section
              title={`Results outside range${b.normalResultsCount ? ` · ${b.normalResultsCount} others normal` : ""}`}
              items={b.abnormalResults}
            />
            <Section title="Imaging / ECG" items={b.imaging} />
            <Section title="Current medicines" items={b.medicines} />
            <Section title="Treatment so far" items={b.treatmentSoFar} />
            <Section title="Tests done" items={b.testsDone} />
            <Section title="Advised, no result yet" items={b.testsPending} />
          </div>
          {(b.flags.length > 0 || b.missing.length > 0) && (
            <div className="card col" style={{ gap: 12 }}>
              <Section
                title="Check: records disagree or look wrong"
                items={b.flags}
                tone="warn"
              />
              <Section title="Not in the records" items={b.missing} />
            </div>
          )}
          {b.patientQuestions.length > 0 && (
            <div className="card col">
              <Section
                title="The patient wants to ask"
                items={b.patientQuestions}
              />
            </div>
          )}
          <p
            className="xs faint row"
            style={{ gap: 6, alignItems: "flex-start" }}
          >
            <AlertTriangle size={12} style={{ flex: "none", marginTop: 2 }} />
            {b.caveat}
          </p>
        </div>
      </div>
    </div>
  );
}
