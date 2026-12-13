"use client";

import {
  CalendarCheck,
  CalendarDays,
  Check,
  LocateFixed,
  MapPin,
  Phone,
  Stethoscope,
} from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { PatientApiError } from "../lib/api";
import {
  careApi,
  DEFAULT_RADIUS_KM,
  SLOT_LABEL,
  WIDER_RADIUS_KM,
  type DoctorsNear,
  type MyAppointment,
  type NearbyDoctor,
  type Slot,
  type SlotDay,
} from "../lib/care";
import { useAccount } from "../state/account";
import { Btn, Chip, Empty, Header, Sheet, fmtDate, useToast } from "../ui/kit";
import { DemoBanner } from "../ui/notices";

const MATCH_CHIP: Record<
  NearbyDoctor["match"],
  { tone?: "gold" | "teal"; text: string } | null
> = {
  best: { tone: "teal", text: "Best match for your report" },
  general: { text: "General physician" },
  other: null,
};

type Where =
  | { state: "asking" }
  | { state: "denied" }
  | { state: "ready"; lat: number; lng: number };

function useLocation(): [Where, () => void] {
  const [where, setWhere] = useState<Where>({ state: "asking" });
  const ask = useCallback(() => {
    setWhere({ state: "asking" });
    if (typeof navigator === "undefined" || !navigator.geolocation)
      return setWhere({ state: "denied" });
    navigator.geolocation.getCurrentPosition(
      (p) =>
        setWhere({
          state: "ready",
          lat: p.coords.latitude,
          lng: p.coords.longitude,
        }),
      () => setWhere({ state: "denied" }),
      { enableHighAccuracy: false, timeout: 12_000, maximumAge: 600_000 },
    );
  }, []);
  useEffect(ask, [ask]);
  return [where, ask];
}

/** Doctors and clinics near the person, the best match for this report first. Nothing here uses AI credits. */
export function DoctorsScreen() {
  const caseId = useSearchParams().get("id") ?? "";
  const { active } = useAccount();
  const profileId = active!.id;
  const [where, retry] = useLocation();
  const [radius, setRadius] = useState(DEFAULT_RADIUS_KM);
  const [found, setFound] = useState<DoctorsNear | null>(null);
  const [error, setError] = useState(false);
  const [booking, setBooking] = useState<NearbyDoctor | null>(null);

  useEffect(() => {
    if (where.state !== "ready" || !caseId) return;
    let live = true;
    setFound(null);
    setError(false);
    careApi()
      .doctorsNear(profileId, caseId, where.lat, where.lng, radius)
      .then((r) => live && setFound(r))
      .catch(() => live && setError(true));
    return () => {
      live = false;
    };
  }, [where, radius, profileId, caseId]);

  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header
        title="Doctors near you"
        sub={`Within ${radius} km · for ${active?.name}`}
      />
      <div className="scroll">
        <div className="page col" style={{ gap: 12 }}>
          <DemoBanner />
          {found && found.doctors.some((d) => d.match === "best") && (
            <p className="muted sm" data-testid="match-note">
              Doctors who suit your report best are shown first.
            </p>
          )}
          {where.state === "asking" && (
            <p className="muted center" style={{ padding: 30 }}>
              <LocateFixed size={18} className="teal" /> Finding where you are…
            </p>
          )}
          {where.state === "denied" && (
            <Empty
              icon={<MapPin size={30} />}
              title="We need your location"
              body="Allow location for Rohini in your browser or phone settings, so we can show doctors within 10 km. It is used for this search only and never saved."
              action={
                <Btn kind="gold" onClick={retry}>
                  Try again
                </Btn>
              }
            />
          )}
          {where.state === "ready" && error && (
            <p role="alert" className="muted">
              We couldn&apos;t load doctors near you. Please try again.
            </p>
          )}
          {where.state === "ready" && !error && found === null && (
            <p className="muted">Looking for doctors near you…</p>
          )}
          {found && found.doctors.length === 0 && (
            <Empty
              icon={<Stethoscope size={30} />}
              title={`No partner doctors within ${radius} km yet`}
              body="Rohini is adding doctors and clinics city by city."
              action={
                radius < WIDER_RADIUS_KM ? (
                  <Btn kind="gold" onClick={() => setRadius(WIDER_RADIUS_KM)}>
                    Search within {WIDER_RADIUS_KM} km
                  </Btn>
                ) : undefined
              }
            />
          )}
          {found?.doctors.map((d) => (
            <DoctorCard key={d.id} d={d} onBook={() => setBooking(d)} />
          ))}
          {found && found.doctors.length > 0 && radius < WIDER_RADIUS_KM && (
            <button
              type="button"
              className="li"
              onClick={() => setRadius(WIDER_RADIUS_KM)}
            >
              <span className="grow muted">
                Show doctors up to {WIDER_RADIUS_KM} km away
              </span>
            </button>
          )}
          {found && found.doctors.some((d) => d.featured) && (
            <p className="xs faint">
              “Partner” listings are paid. They never rank above a better match
              for your report.
            </p>
          )}
        </div>
      </div>
      <BookSheet
        doctor={booking}
        onClose={() => setBooking(null)}
        caseId={caseId}
        runId={found?.runId ?? null}
        profileId={profileId}
      />
    </div>
  );
}

function DoctorCard({ d, onBook }: { d: NearbyDoctor; onBook: () => void }) {
  const chip = MATCH_CHIP[d.match];
  return (
    <section
      className="card col"
      style={{ gap: 8 }}
      data-testid="doctor-card"
      aria-label={d.label}
    >
      <div className="row" style={{ alignItems: "flex-start" }}>
        <div className="grow">
          <h2 className="h3">{d.label}</h2>
          <div className="xs muted">
            {[d.specialty, d.city].filter(Boolean).join(" · ")}
          </div>
        </div>
        <span className="chip">
          <MapPin size={12} />
          {d.distanceKm < 1
            ? `${Math.round(d.distanceKm * 1000)} m`
            : `${d.distanceKm.toFixed(1)} km`}
        </span>
      </div>
      <div className="row wrap" style={{ gap: 6 }}>
        {chip && (
          <Chip tone={chip.tone}>
            {chip.tone === "teal" && <Check size={12} />}
            {chip.text}
          </Chip>
        )}
        {d.featured && <Chip tone="gold">Partner</Chip>}
      </div>
      <div className="row wrap" style={{ gap: 8 }}>
        <Btn kind="gold" small onClick={onBook}>
          <CalendarDays size={14} /> Book a visit
        </Btn>
        {d.phone && (
          <a
            className="btn ghost sm"
            href={`tel:${d.phone.replace(/[^+\d]/g, "")}`}
          >
            <Phone size={14} /> Call
          </a>
        )}
      </div>
    </section>
  );
}

const SLOTS: Slot[] = ["morning", "afternoon", "evening"];
const dayLabel = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });

function BookSheet({
  doctor,
  onClose,
  caseId,
  runId,
  profileId,
}: {
  doctor: NearbyDoctor | null;
  onClose: () => void;
  caseId: string;
  runId: string | null;
  profileId: string;
}) {
  const router = useRouter();
  const toast = useToast();
  const [days, setDays] = useState<SlotDay[] | null>(null);
  const [day, setDay] = useState<string | null>(null);
  const [slot, setSlot] = useState<Slot | null>(null);
  const [label, setLabel] = useState("");
  const [share, setShare] = useState(true);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!doctor) return;
    setDays(null);
    setDay(null);
    setSlot(null);
    setErr(null);
    careApi()
      .openSlots(doctor.code)
      .then((d) =>
        setDays(d.filter((x) => x.morning || x.afternoon || x.evening)),
      )
      .catch(() => setDays([]));
  }, [doctor]);

  const chosen = days?.find((d) => d.date === day);
  const submit = async () => {
    if (!doctor || !day || !slot) return;
    setBusy(true);
    setErr(null);
    try {
      await careApi().book({
        profileId,
        code: doctor.code,
        date: day,
        slot,
        label: label.trim() || undefined,
        ...(share && runId ? { caseId, runId } : {}),
      });
      toast("Request sent. The clinic will confirm.");
      onClose();
      router.push("/appointments");
    } catch (e) {
      setErr(
        e instanceof PatientApiError && (e.status === 409 || e.status === 422)
          ? e.message
          : "We couldn't send your request. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open={!!doctor} onClose={onClose} label="Book a visit">
      {doctor && (
        <div className="col" style={{ gap: 14 }}>
          <div>
            <h2 className="h2">Book a visit</h2>
            <p className="muted sm">
              {doctor.label}. This is a request: the clinic confirms or suggests
              another time.
            </p>
          </div>
          {days === null ? (
            <p className="muted">Loading open days…</p>
          ) : days.length === 0 ? (
            <p className="muted">
              This clinic is not taking requests in the app right now.
              {doctor.phone ? " You can call them." : ""}
            </p>
          ) : (
            <>
              <div className="field">
                <span className="lbl" id="dayl">
                  Day
                </span>
                <div
                  className="row wrap"
                  role="group"
                  aria-labelledby="dayl"
                  style={{ gap: 6 }}
                >
                  {days.map((d) => (
                    <button
                      type="button"
                      key={d.date}
                      className={`chip chipbtn ${day === d.date ? "teal" : ""}`}
                      aria-pressed={day === d.date}
                      onClick={() => {
                        setDay(d.date);
                        setSlot(null);
                      }}
                    >
                      {dayLabel(d.date)}
                    </button>
                  ))}
                </div>
              </div>
              {chosen && (
                <div className="field">
                  <span className="lbl" id="slotl">
                    Time of day
                  </span>
                  <div className="seg" role="group" aria-labelledby="slotl">
                    {SLOTS.map((s) => (
                      <button
                        type="button"
                        key={s}
                        disabled={!chosen[s]}
                        aria-pressed={slot === s}
                        onClick={() => setSlot(s)}
                      >
                        {SLOT_LABEL[s]}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div className="field">
                <label htmlFor="bl">Name for reception (optional)</label>
                <input
                  id="bl"
                  className="input"
                  maxLength={80}
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  placeholder="e.g. Rohan V, phone ending 4321"
                  autoComplete="off"
                />
              </div>
              {runId && (
                <button
                  type="button"
                  className="row cbrow"
                  role="checkbox"
                  aria-checked={share}
                  onClick={() => setShare((v) => !v)}
                  data-testid="share-consent"
                >
                  <span className="check" aria-checked={share}>
                    {share ? <Check size={16} /> : null}
                  </span>
                  <span className="sm">
                    Share my Rohini report with this clinic. Once they accept,
                    the doctor sees a short summary of my records, so they can
                    prepare. Cancelling the request takes it back.
                  </span>
                </button>
              )}
              {err && (
                <p
                  role="alert"
                  className="xs"
                  style={{ color: "var(--danger)" }}
                >
                  {err}
                </p>
              )}
              <Btn
                kind="gold"
                block
                disabled={!day || !slot || busy}
                onClick={submit}
              >
                <CalendarCheck size={16} />
                {busy ? "Sending…" : "Send request"}
              </Btn>
            </>
          )}
        </div>
      )}
    </Sheet>
  );
}

const STATUS_CHIP: Record<
  MyAppointment["status"],
  { tone?: "gold" | "teal" | "danger"; text: string }
> = {
  requested: { tone: "gold", text: "Waiting for the clinic" },
  confirmed: { tone: "teal", text: "Confirmed" },
  declined: { tone: "danger", text: "Not available" },
  cancelled: { text: "Cancelled" },
  expired: { text: "No answer" },
};

/** The person's appointment requests and the clinics' answers. */
export function AppointmentsScreen() {
  const router = useRouter();
  const toast = useToast();
  const [items, setItems] = useState<MyAppointment[] | null>(null);
  const [error, setError] = useState(false);
  const load = useCallback(() => {
    careApi()
      .myAppointments()
      .then(setItems)
      .catch(() => setError(true));
  }, []);
  useEffect(load, [load]);
  const cancel = async (id: string) => {
    await careApi()
      .cancel(id)
      .catch(() => undefined);
    toast("Request cancelled");
    load();
  };
  return (
    <div className="scroll">
      <div className="page col" style={{ gap: 12 }}>
        <DemoBanner />
        {error ? (
          <p role="alert" className="muted">
            We couldn&apos;t load your appointments. Please try again.
          </p>
        ) : items === null ? (
          <p className="muted">Loading…</p>
        ) : items.length === 0 ? (
          <Empty
            icon={<CalendarDays size={30} />}
            title="No appointments yet"
            body="Open a report and choose “Find a doctor near you” to book a visit."
            action={
              <Btn kind="gold" onClick={() => router.push("/reports")}>
                Your reports
              </Btn>
            }
          />
        ) : (
          items.map((a) => (
            <section
              key={a.id}
              className="card col"
              style={{ gap: 6 }}
              data-testid="my-appointment"
            >
              <div className="row">
                <h2 className="h3 grow">{a.clinicLabel}</h2>
                <Chip tone={STATUS_CHIP[a.status].tone}>
                  {STATUS_CHIP[a.status].text}
                </Chip>
              </div>
              <div className="sm muted">
                {fmtDate(a.date)} · {SLOT_LABEL[a.slot]}
              </div>
              {a.reply && <p className="sm">“{a.reply}”</p>}
              <div className="row wrap" style={{ gap: 8 }}>
                {a.clinicPhone && (
                  <a
                    className="btn ghost sm"
                    href={`tel:${a.clinicPhone.replace(/[^+\d]/g, "")}`}
                  >
                    <Phone size={14} /> Call clinic
                  </a>
                )}
                {(a.status === "requested" || a.status === "confirmed") && (
                  <Btn kind="quiet" small onClick={() => cancel(a.id)}>
                    Cancel
                  </Btn>
                )}
              </div>
            </section>
          ))
        )}
      </div>
    </div>
  );
}
