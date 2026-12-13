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
  type NearQuery,
  type PartnerCity,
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
  | { state: "ready"; lat: number; lng: number }
  /** The person said no (or a setting blocks it): browsers do not ask again, so offer a city instead. */
  | { state: "denied" }
  /** The phone could not tell where it is, or took too long: trying again can work. */
  | { state: "unavailable" }
  | { state: "timeout" }
  /** No location in this browser, or the page is not on a secure (https) address. */
  | { state: "unsupported" };

/** Approximate location, asked once when the screen opens (the person just chose "Find a doctor"). */
function useLocation(): [Where, () => void] {
  const [where, setWhere] = useState<Where>({ state: "asking" });
  const ask = useCallback(() => {
    if (
      typeof navigator === "undefined" ||
      !navigator.geolocation ||
      (typeof window !== "undefined" && window.isSecureContext === false)
    ) {
      setWhere({ state: "unsupported" });
      return;
    }
    setWhere({ state: "asking" });
    navigator.geolocation.getCurrentPosition(
      (p) =>
        setWhere({
          state: "ready",
          lat: p.coords.latitude,
          lng: p.coords.longitude,
        }),
      (e) =>
        setWhere({
          state:
            e.code === 1 ? "denied" : e.code === 3 ? "timeout" : "unavailable",
        }),
      { enableHighAccuracy: false, timeout: 15_000, maximumAge: 600_000 },
    );
  }, []);
  useEffect(ask, [ask]);
  return [where, ask];
}

const LOCATION_PROBLEM: Record<
  "denied" | "unavailable" | "timeout" | "unsupported",
  { title: string; body: string; retry: boolean }
> = {
  denied: {
    title: "Location is turned off for Rohini",
    body: "To see doctors within 10 km, allow location for Rohini in your browser or phone settings, then try again. Or choose your city below. Your location is used for this search only and never saved.",
    retry: true,
  },
  unavailable: {
    title: "We couldn't find where you are",
    body: "Your phone could not tell us your location just now. Check that location is switched on, then try again, or choose your city below.",
    retry: true,
  },
  timeout: {
    title: "Finding your location took too long",
    body: "Try again, ideally near a window or with Wi-Fi on, or choose your city below.",
    retry: true,
  },
  unsupported: {
    title: "Location isn't available here",
    body: "This browser cannot share a location with Rohini. Choose your city below instead.",
    retry: false,
  },
};

/** Doctors and clinics near the person, the best match for this report first. Nothing here uses AI credits. */
export function DoctorsScreen() {
  const caseId = useSearchParams().get("id") ?? "";
  const router = useRouter();
  const { active } = useAccount();
  const profileId = active!.id;
  const [where, retry] = useLocation();
  const [radius, setRadius] = useState(DEFAULT_RADIUS_KM);
  const [city, setCity] = useState<string | null>(null);
  const [picking, setPicking] = useState(false);
  const [found, setFound] = useState<DoctorsNear | null>(null);
  const [error, setError] = useState(false);
  const [booking, setBooking] = useState<NearbyDoctor | null>(null);
  const [attempt, setAttempt] = useState(0);

  const query: NearQuery | null = city
    ? { city }
    : where.state === "ready"
      ? { lat: where.lat, lng: where.lng, radiusKm: radius }
      : null;
  const queryKey = query ? JSON.stringify(query) : null;

  useEffect(() => {
    if (!queryKey || !caseId) return;
    let live = true;
    setFound(null);
    setError(false);
    careApi()
      .doctorsNear(profileId, caseId, JSON.parse(queryKey) as NearQuery)
      .then((r) => live && setFound(r))
      .catch(() => live && setError(true));
    return () => {
      live = false;
    };
  }, [queryKey, profileId, caseId, attempt]);

  const useMyLocation = () => {
    setCity(null);
    setPicking(false);
    retry();
  };
  const problem =
    !city && where.state !== "ready" && where.state !== "asking"
      ? LOCATION_PROBLEM[where.state]
      : null;
  const showPicker = !city && (picking || !!problem);

  if (!caseId) {
    return (
      <div className="grow col" style={{ minHeight: 0 }}>
        <Header title="Doctors near you" back="/reports" />
        <div className="page">
          <Empty
            icon={<Stethoscope size={30} />}
            title="Open a report first"
            body="Doctors are matched to a report, so choose one of your reports and tap “Find a doctor”."
            action={
              <Btn kind="gold" onClick={() => router.push("/reports")}>
                Your reports
              </Btn>
            }
          />
        </div>
      </div>
    );
  }

  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header
        title="Doctors near you"
        sub={`${city ? `In ${city}` : `Within ${radius} km`} · for ${active?.name}`}
      />
      <div className="scroll">
        <div className="page col" style={{ gap: 12 }}>
          <DemoBanner />
          {found && found.doctors.some((d) => d.match === "best") && (
            <p className="muted sm" data-testid="match-note">
              Doctors who suit your report best are shown first.
            </p>
          )}
          {!city && where.state === "asking" && (
            <p className="muted center" style={{ padding: 30 }}>
              <LocateFixed size={18} className="teal" /> Finding where you are…
            </p>
          )}
          {problem && (
            <Empty
              icon={<MapPin size={30} />}
              title={problem.title}
              body={problem.body}
              action={
                problem.retry ? (
                  <Btn kind="gold" onClick={retry}>
                    Try again
                  </Btn>
                ) : undefined
              }
            />
          )}
          {showPicker && <CityPicker onPick={(c) => setCity(c)} />}
          {query && error && (
            <div role="alert" className="col" style={{ gap: 8 }}>
              <p className="muted">
                We couldn&apos;t load doctors. Check your connection and try
                again.
              </p>
              <Btn kind="ghost" small onClick={() => setAttempt((n) => n + 1)}>
                Try again
              </Btn>
            </div>
          )}
          {query && !error && found === null && (
            <p className="muted">Looking for doctors…</p>
          )}
          {found && found.doctors.length === 0 && (
            <Empty
              icon={<Stethoscope size={30} />}
              title={
                found.city
                  ? `No partner doctors in ${found.city} yet`
                  : `No partner doctors within ${radius} km yet`
              }
              body="Rohini is adding doctors and clinics city by city."
              action={
                !city && radius < WIDER_RADIUS_KM ? (
                  <Btn kind="gold" onClick={() => setRadius(WIDER_RADIUS_KM)}>
                    Search within {WIDER_RADIUS_KM} km
                  </Btn>
                ) : undefined
              }
            />
          )}
          {found?.doctors.map((d) => (
            <DoctorCard
              key={d.id}
              d={d}
              showDistance={!found.city}
              onBook={() => setBooking(d)}
            />
          ))}
          {found &&
            !city &&
            found.doctors.length > 0 &&
            radius < WIDER_RADIUS_KM && (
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
          {city ? (
            <button type="button" className="li" onClick={useMyLocation}>
              <LocateFixed size={16} className="teal" />
              <span className="grow muted">Use my location instead</span>
            </button>
          ) : (
            where.state === "ready" &&
            !picking && (
              <button
                type="button"
                className="li"
                onClick={() => setPicking(true)}
              >
                <MapPin size={16} className="teal" />
                <span className="grow muted">Search by city instead</span>
              </button>
            )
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

/** The cities that have listed doctors, so the person never picks one with nobody in it. */
function CityPicker({ onPick }: { onPick: (city: string) => void }) {
  const [cities, setCities] = useState<PartnerCity[] | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    careApi()
      .cities()
      .then(setCities)
      .catch(() => setFailed(true));
  }, []);
  return (
    <section className="card col" style={{ gap: 8 }} data-testid="city-picker">
      <h2 className="h3">Choose your city</h2>
      {failed ? (
        <p className="muted sm">We couldn&apos;t load the list of cities.</p>
      ) : cities === null ? (
        <p className="muted sm">Loading cities…</p>
      ) : cities.length === 0 ? (
        <p className="muted sm">
          Rohini has no partner doctors listed yet. They are being added city by
          city.
        </p>
      ) : (
        <div className="row wrap" style={{ gap: 6 }}>
          {cities.map((c) => (
            <button
              type="button"
              key={c.city}
              className="chip chipbtn"
              onClick={() => onPick(c.city)}
            >
              {c.city}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

function DoctorCard({
  d,
  onBook,
  showDistance = true,
}: {
  d: NearbyDoctor;
  onBook: () => void;
  showDistance?: boolean;
}) {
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
        {showDistance && (
          <span className="chip">
            <MapPin size={12} />
            {d.distanceKm < 1
              ? `${Math.round(d.distanceKm * 1000)} m`
              : `${d.distanceKm.toFixed(1)} km`}
          </span>
        )}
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
