"use client";

import { CalendarDays, Check, ChevronDown, CirclePlus, ClipboardList, FileText, Menu, Plus, Settings, Users, Wallet } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { patientApi } from "../lib/api";
import { key, useSwr } from "../lib/swr";
import { MAX_PROFILES } from "../lib/constants";
import type { ReportListItem } from "../lib/schemas";
import { useAccount } from "../state/account";
import { Avatar, Btn, Sheet, Wordmark, firstName, useToast } from "./kit";
import { reportHref } from "../lib/routes";
import { useMyClinics } from "../screens/clinic";

/** Top-bar profile switcher. Everything on screen belongs to the selected person only. */
export function ProfileSwitcher() {
  const { profiles, active, choose } = useAccount();
  const router = useRouter();
  const pathname = usePathname();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  if (!active) return null;
  const onCasePage = /^\/(analysis|report|ask)\/?$/.test(pathname);
  return (
    <>
      <button type="button" className="row switcher" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-label={`Active profile ${active.name}. Switch profile`}>
        <Avatar p={active} size="sm" />
        <span style={{ fontWeight: 600, fontSize: ".92rem" }}>{firstName(active.name)}</span>
        <ChevronDown size={16} className="faint" />
      </button>
      <Sheet open={open} onClose={() => setOpen(false)} label="Switch profile">
        <h2 className="h2" style={{ marginBottom: 6 }}>Switch profile</h2>
        <p className="xs muted" style={{ marginBottom: 8 }}>Everything on screen (reports, documents, conversations) belongs to the selected person only.</p>
        {profiles.map((p) => (
          <button
            type="button"
            key={p.id}
            className="li"
            onClick={() => {
              if (p.id !== active.id) {
                choose(p.id);
                toast(`Now viewing ${firstName(p.name)}'s records`);
                if (onCasePage) router.push("/new");
              }
              setOpen(false);
            }}
          >
            <Avatar p={p} />
            <div className="grow">
              <div style={{ fontWeight: 600 }}>{p.name}</div>
              <div className="xs muted">{p.age !== null ? `${p.age} · ` : ""}{p.sex}</div>
            </div>
            {p.id === active.id && <Check className="teal" aria-label="Selected" />}
          </button>
        ))}
        <div className="row wrap" style={{ marginTop: 12 }}>
          {profiles.length < MAX_PROFILES ? (
            <Btn kind="ghost" onClick={() => { setOpen(false); router.push("/profiles/new"); }}><Plus size={16} />Add profile</Btn>
          ) : (
            <span className="xs muted">Five of five profiles used.</span>
          )}
          <Btn kind="quiet" onClick={() => { setOpen(false); router.push("/profiles"); }}><Users size={16} />All profiles</Btn>
        </div>
      </Sheet>
    </>
  );
}

const TITLES: [RegExp, string][] = [
  [/^\/new/, "New case"],
  [/^\/reports/, "Past reports"],
  [/^\/credits/, "Reports & credits"],
  [/^\/settings$/, "Settings"],
  [/^\/appointments/, "Appointments"],
  [/^\/clinic$/, "Clinic"],
];
const isDetail = (p: string) => /^\/(analysis|report|ask|doctors)\/?$/.test(p) || /^\/clinic\/brief/.test(p) || /^\/settings\/./.test(p) || /^\/credits\/./.test(p);

/** Chat-first shell: one slim bar (menu, title, reports left, profile) and the page. No dashboard, no tabs. */
export function AppShell({ children }: { children: ReactNode }) {
  const { active, credits } = useAccount();
  const pathname = usePathname() ?? "";
  const router = useRouter();
  const [menu, setMenu] = useState(false);
  const detail = isDetail(pathname);
  const title = TITLES.find(([re]) => re.test(pathname))?.[1] ?? "";
  const go = (to: string) => { setMenu(false); router.push(to); };
  const clinics = useMyClinics();

  // The menu's recent reports come from the same cache as the Past reports page, so opening it is instant after the first visit.
  const profileId = active?.id;
  const { data: loaded, error: recentErr } = useSwr<ReportListItem[]>(menu && profileId ? key(profileId, "reports") : null, (signal) => patientApi.listReports(profileId!, { signal }));
  const recent = loaded ?? (recentErr ? [] : null);

  return (
    <div className="shell">
      <div className="main">
        {!detail && (
          <div className="topbar">
            <button type="button" className="ib" aria-label="Menu" onClick={() => setMenu(true)}><Menu size={22} /></button>
            <span className="grow"><span className="h3 serif" style={{ fontSize: "1.25rem" }}>{title}</span></span>
            <button type="button" className="chip gold chipbtn" onClick={() => router.push("/credits")} aria-label={`${credits?.balance ?? 0} reports available`}><Wallet size={13} />{credits?.balance ?? 0}</button>
            <ProfileSwitcher />
          </div>
        )}
        {children}
      </div>
      <Sheet open={menu} onClose={() => setMenu(false)} label="Menu">
        <div className="row" style={{ marginBottom: 10 }}><Wordmark size={20} /></div>
        <Btn kind="gold" block onClick={() => go("/new")}><CirclePlus size={18} />New case</Btn>
        <div className="eyebrow" style={{ margin: "16px 0 4px" }}>Past reports{active ? ` · ${firstName(active.name)}` : ""}</div>
        {recent === null ? <p className="muted sm">Loading…</p> : recent.length === 0 ? <p className="muted sm">None yet for this profile.</p> : recent.slice(0, 5).map((c) => (
          <button type="button" key={c.caseId} className="li" onClick={() => go(reportHref(c.caseId, c.status))}>
            <FileText size={18} className="teal" /><span className="grow clamp2">{c.title}</span>
            {c.status === "processing" && <span className="chip gold">In progress</span>}
          </button>
        ))}
        {recent && recent.length > 5 && <button type="button" className="li" onClick={() => go("/reports")}><span className="grow">See all</span></button>}
        {recent && recent.length > 0 && recent.length <= 5 && <button type="button" className="li" onClick={() => go("/reports")}><span className="grow muted">All past reports</span></button>}
        <div className="divider" style={{ margin: "10px 0" }} />
        <button type="button" className="li" onClick={() => go("/credits")}><Wallet size={18} className="teal" /><span className="grow">Reports & credits</span><span className="chip gold">{credits?.balance ?? 0}</span></button>
        <button type="button" className="li" onClick={() => go("/appointments")}><CalendarDays size={18} className="teal" /><span className="grow">Appointments</span></button>
        {clinics && clinics.length > 0 && <button type="button" className="li" onClick={() => go("/clinic")}><ClipboardList size={18} className="teal" /><span className="grow">Clinic</span></button>}
        <button type="button" className="li" onClick={() => go("/settings")}><Settings size={18} className="teal" /><span className="grow">Settings</span></button>
      </Sheet>
    </div>
  );
}
