// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  createMockCareApi,
  decodeBrief,
  setCareApiForTests,
  type CareApi,
  type NearbyDoctor,
  type NearQuery,
} from "@/v2/lib/care";
import { BriefScreen, ClinicScreen, briefHref } from "@/v2/screens/clinic";
import { AppointmentsScreen, DoctorsScreen } from "@/v2/screens/doctors";
import { renderInApp, setup } from "./harness";
import { nav } from "./nav-state";

/** The patient-screen rule of no-internals.test.tsx: no agent or specialist vocabulary on a patient screen. */
const FORBIDDEN =
  /specialist|\bagents?\b|perspective|cardiolog|nephrolog|neurolog|endocrinolog|\bmodels?\b|\bllm\b/i;

vi.mock("next/navigation", async () =>
  (await import("./nav-state")).navigationMock(),
);

const here = { coords: { latitude: 22.72, longitude: 75.86 } };
/** The browser's answer: a position, or a GeolocationPositionError code (1 refused, 2 unavailable, 3 timeout). */
function allowLocation(answer: true | false | 1 | 2 | 3 = true) {
  const code = answer === true ? 0 : answer === false ? 1 : answer;
  const calls = { n: 0 };
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: {
      getCurrentPosition: (
        ok: (p: unknown) => void,
        no: (e: { code: number }) => void,
      ) => {
        calls.n += 1;
        return code === 0 ? ok(here) : no({ code });
      },
    },
  });
  return calls;
}
const near = (doctors: NearbyDoctor[] = []) =>
  vi.fn(async (_p: string, _c: string, where: NearQuery) => ({
    suggested: [],
    runId: "r1",
    radiusKm: "city" in where ? null : where.radiusKm,
    city: "city" in where ? where.city : null,
    doctors,
  }));
const doctor = (over: Partial<NearbyDoctor>): NearbyDoctor => ({
  id: "x",
  code: "CODE0001",
  label: "Clinic",
  kind: "clinic",
  city: "Indore",
  specialty: null,
  phone: null,
  distanceKm: 1,
  featured: false,
  match: "other",
  ...over,
});

let care: CareApi;
beforeEach(() => {
  localStorage.removeItem("rhmock.care.v1");
  care = createMockCareApi();
  setCareApiForTests(care);
});
afterEach(() => {
  cleanup();
  setCareApiForTests(null);
});

describe("doctors near the report (patient)", () => {
  it("asks within 10 km and shows the best match first, with a neutral label", async () => {
    await setup({ path: "/doctors", search: "id=c1" });
    allowLocation();
    const search = near([
      doctor({
        id: "a",
        label: "Heart Care Clinic",
        specialty: "Heart care",
        match: "best",
        distanceKm: 6.4,
      }),
      doctor({
        id: "b",
        label: "Family Doc",
        match: "general",
        distanceKm: 0.8,
        phone: "+91 98000 00000",
      }),
    ]);
    setCareApiForTests({ ...care, doctorsNear: search });
    renderInApp(<DoctorsScreen />);
    const cards = await screen.findAllByTestId("doctor-card");
    expect(search).toHaveBeenCalledWith("p-owner", "c1", {
      lat: 22.72,
      lng: 75.86,
      radiusKm: 10,
    });
    expect(within(cards[0]).getByText("6.4 km")).toBeTruthy();
    expect(within(cards[0]).getByText("Heart Care Clinic")).toBeTruthy();
    expect(
      within(cards[0]).getByText(/Best match for your report/),
    ).toBeTruthy();
    expect(within(cards[1]).getByText(/General physician/)).toBeTruthy();
    expect(
      within(cards[1]).getByRole("link", { name: /Call/ }).getAttribute("href"),
    ).toBe("tel:+919800000000");
    expect(document.body.textContent?.match(FORBIDDEN)?.[0] ?? null).toBeNull();
  });

  it("offers a wider search when nobody is within 10 km", async () => {
    await setup({ path: "/doctors", search: "id=c1" });
    allowLocation();
    const search = near();
    setCareApiForTests({ ...care, doctorsNear: search });
    renderInApp(<DoctorsScreen />);
    fireEvent.click(
      await screen.findByRole("button", { name: /Search within 25 km/ }),
    );
    await waitFor(() =>
      expect(search).toHaveBeenLastCalledWith("p-owner", "c1", {
        lat: 22.72,
        lng: 75.86,
        radiusKm: 25,
      }),
    );
  });

  it("refused: says how to turn location on and offers the city list", async () => {
    await setup({ path: "/doctors", search: "id=c1" });
    allowLocation(1);
    const search = near([doctor({ label: "City Clinic", distanceKm: 0 })]);
    setCareApiForTests({ ...care, doctorsNear: search });
    renderInApp(<DoctorsScreen />);
    expect(
      await screen.findByText("Location is turned off for Rohini"),
    ).toBeTruthy();
    expect(screen.getByText(/never saved/)).toBeTruthy();
    const picker = await screen.findByTestId("city-picker");
    fireEvent.click(
      await within(picker).findByRole("button", { name: "Indore" }),
    );
    const card = await screen.findByTestId("doctor-card");
    expect(search).toHaveBeenCalledWith("p-owner", "c1", { city: "Indore" });
    expect(within(card).queryByText(/km|\bm$/)).toBeNull();
    expect(screen.getByText(/In Indore/)).toBeTruthy();
    expect(screen.queryByText("Location is turned off for Rohini")).toBeNull();
  });

  it.each([
    [2, "We couldn't find where you are"],
    [3, "Finding your location took too long"],
  ] as const)(
    "error %s: a fitting message, and Try again asks again",
    async (code, title) => {
      await setup({ path: "/doctors", search: "id=c1" });
      const calls = allowLocation(code);
      renderInApp(<DoctorsScreen />);
      expect(await screen.findByText(title)).toBeTruthy();
      expect(screen.getByTestId("city-picker")).toBeTruthy();
      allowLocation(true);
      const before = calls.n;
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
      expect(await screen.findAllByTestId("doctor-card")).not.toHaveLength(0);
      expect(before).toBe(1);
    },
  );

  it("no location in this browser: goes straight to the city list", async () => {
    await setup({ path: "/doctors", search: "id=c1" });
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: undefined,
    });
    renderInApp(<DoctorsScreen />);
    expect(
      await screen.findByText("Location isn't available here"),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
    expect(screen.getByTestId("city-picker")).toBeTruthy();
  });

  it("can switch from location to a city and back", async () => {
    await setup({ path: "/doctors", search: "id=c1" });
    const calls = allowLocation(true);
    const search = near([doctor({ distanceKm: 3 })]);
    setCareApiForTests({ ...care, doctorsNear: search });
    renderInApp(<DoctorsScreen />);
    await screen.findAllByTestId("doctor-card");
    fireEvent.click(
      screen.getByRole("button", { name: /Search by city instead/ }),
    );
    fireEvent.click(await screen.findByRole("button", { name: "Indore" }));
    await waitFor(() =>
      expect(search).toHaveBeenLastCalledWith("p-owner", "c1", {
        city: "Indore",
      }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: /Use my location instead/ }),
    );
    await waitFor(() => expect(calls.n).toBe(2));
    await waitFor(() =>
      expect(search).toHaveBeenLastCalledWith("p-owner", "c1", {
        lat: 22.72,
        lng: 75.86,
        radiusKm: 10,
      }),
    );
  });

  it("a failed search can be retried", async () => {
    await setup({ path: "/doctors", search: "id=c1" });
    allowLocation(true);
    const ok = near([doctor({})]);
    const flaky = vi.fn(async (...a: Parameters<typeof ok>) => {
      if (flaky.mock.calls.length === 1) throw new Error("offline");
      return ok(...a);
    });
    setCareApiForTests({ ...care, doctorsNear: flaky });
    renderInApp(<DoctorsScreen />);
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findAllByTestId("doctor-card")).toHaveLength(1);
  });

  it("without a report it says to open one, instead of waiting forever", async () => {
    await setup({ path: "/doctors", search: "" });
    allowLocation(true);
    renderInApp(<DoctorsScreen />);
    expect(await screen.findByText("Open a report first")).toBeTruthy();
  });

  it("books a visit and shares the report only with consent", async () => {
    await setup({ path: "/doctors", search: "id=c1" });
    allowLocation();
    const book = vi.fn(care.book);
    setCareApiForTests({ ...care, book });
    renderInApp(<DoctorsScreen />);
    const first = (await screen.findAllByTestId("doctor-card"))[0];
    fireEvent.click(
      within(first).getByRole("button", { name: /Book a visit/ }),
    );
    const dialog = await screen.findByRole("dialog");
    const days = await within(dialog).findAllByRole("button", {
      pressed: false,
    });
    fireEvent.click(days.find((b) => b.className.includes("chip"))!);
    fireEvent.click(within(dialog).getByRole("button", { name: "Afternoon" }));
    expect(
      within(dialog).getByTestId("share-consent").getAttribute("aria-checked"),
    ).toBe("true");
    fireEvent.click(
      within(dialog).getByRole("button", { name: /Send request/ }),
    );
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/appointments"));
    expect(book.mock.calls[0][0]).toMatchObject({
      profileId: "p-owner",
      slot: "afternoon",
      caseId: "c1",
      runId: "demo-run-c1",
    });
  });

  it("does not attach the report when the person unticks sharing", async () => {
    await setup({ path: "/doctors", search: "id=c1" });
    allowLocation();
    const book = vi.fn(care.book);
    setCareApiForTests({ ...care, book });
    renderInApp(<DoctorsScreen />);
    fireEvent.click(
      within((await screen.findAllByTestId("doctor-card"))[0]).getByRole(
        "button",
        { name: /Book a visit/ },
      ),
    );
    const dialog = await screen.findByRole("dialog");
    const days = await within(dialog).findAllByRole("button", {
      pressed: false,
    });
    fireEvent.click(days.find((b) => b.className.includes("chip"))!);
    fireEvent.click(within(dialog).getByRole("button", { name: "Afternoon" }));
    fireEvent.click(within(dialog).getByTestId("share-consent"));
    fireEvent.click(
      within(dialog).getByRole("button", { name: /Send request/ }),
    );
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/appointments"));
    expect(book.mock.calls[0][0].caseId).toBeUndefined();
    expect(book.mock.calls[0][0].runId).toBeUndefined();
  });
});

describe("the clinic's side", () => {
  const request = async (withCase: boolean) => {
    const day = new Date(Date.now() + 86_400_000).toISOString().slice(0, 10);
    await care.book({
      profileId: "p-owner",
      code: "DEMOHEART1",
      date: day,
      slot: "morning",
      label: "A K",
      ...(withCase ? { caseId: "c1", runId: "r1" } : {}),
    });
  };

  it("accepting a request that carries a report opens the doctor brief", async () => {
    await setup({ path: "/clinic" });
    await request(true);
    renderInApp(<ClinicScreen />);
    const card = await screen.findByTestId("clinic-request");
    expect(within(card).getByText(/shared their Rohini report/)).toBeTruthy();
    fireEvent.click(within(card).getByRole("button", { name: "Accept" }));
    const id = (await care.clinicAppointments("demo-clinic"))[0].id;
    await waitFor(() =>
      expect(nav.push).toHaveBeenCalledWith(briefHref("demo-clinic", id)),
    );
  });

  it("no brief before accepting, and the brief after", async () => {
    await setup();
    await request(true);
    const id = (await care.clinicAppointments("demo-clinic"))[0].id;
    await expect(care.brief("demo-clinic", id)).rejects.toThrow();
    await care.decide("demo-clinic", id, "confirmed");
    nav.search = `p=demo-clinic&a=${id}`;
    renderInApp(<BriefScreen />);
    const brief = await screen.findByTestId("doctor-brief");
    for (const heading of [
      "Presenting",
      "Current medicines",
      "Treatment so far",
      "The patient wants to ask",
    ])
      expect(within(brief).getByText(new RegExp(heading))).toBeTruthy();
    expect(within(brief).getByText("Atorvastatin 20 mg 0-0-1")).toBeTruthy();
    expect(
      within(brief).getByText(/verify against the original documents/),
    ).toBeTruthy();
  });

  it("a declined request never opens a brief", async () => {
    await setup();
    await request(true);
    const id = (await care.clinicAppointments("demo-clinic"))[0].id;
    await care.decide("demo-clinic", id, "declined");
    await expect(care.brief("demo-clinic", id)).rejects.toThrow();
  });

  it("the patient sees the clinic's answer", async () => {
    await setup({ path: "/appointments" });
    await request(false);
    const id = (await care.clinicAppointments("demo-clinic"))[0].id;
    await care.decide("demo-clinic", id, "confirmed", "Come at 10:30");
    renderInApp(<AppointmentsScreen />);
    const item = await screen.findByTestId("my-appointment");
    expect(within(item).getByText("Confirmed")).toBeTruthy();
    expect(within(item).getByText(/Come at 10:30/)).toBeTruthy();
  });
});

describe("the brief on the wire", () => {
  it("decodes absent fields as empty, never as errors", () => {
    const b = decodeBrief({
      schema_version: "doctor_brief.v1",
      urgent: false,
      normal_results_count: 0,
      caveat: "c",
      words: 1,
    });
    expect(b.medicines).toEqual([]);
    expect(b.patient).toBeNull();
    expect(b.visit).toBeNull();
  });
});
