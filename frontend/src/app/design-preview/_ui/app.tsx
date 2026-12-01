"use client";
/* eslint-disable react/no-unescaped-entities */
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { Wrench } from "lucide-react";
import { type ReactNode, useState } from "react";
import { AppProvider, useApp } from "../_lib/store";
import { Analysis } from "../_screens/analysis";
import { Consent, GoogleChooser, SignIn, Splash, Tutorial, Welcome } from "../_screens/auth";
import { AskRohini } from "../_screens/followup";
import { NewCaseChat } from "../_screens/chat";
import { Credits, Restore, Transactions } from "../_screens/credits";
import { FamilyManage, ProfileForm, ProfilePicker } from "../_screens/family";
import { CasesScreen, HistoryOverview, HomeScreen, Notifications, ReportHistory } from "../_screens/main";
import { Ops } from "../_screens/ops";
import { Appointments, HealthBook, Meds, Nearby, SecondOpinion } from "../_screens/other";
import { PdfPreview, ReportScreen } from "../_screens/report";
import { Account, ConsentHistory, DeleteAccount, ExportData, Help, Language, NotifPrefs, Privacy, Settings } from "../_screens/settings";
import { DevPanel } from "./devpanel";
import { AppShell } from "./shell";

const PUBLIC = ["splash", "welcome", "signin", "google"];
const AUTHING = ["consent", "tutorial", "tutorial-replay"];
const TAB_ROOTS = ["home", "cases", "book", "meds", "appts", "nearby", "second", "credits", "settings"];
const BARE = ["chat", "analysis", "ask"];

function Router({ route }: { route: string }): ReactNode {
  const [path, query = ""] = route.split("?");
  const [root, id] = path.split("/");
  const q = new URLSearchParams(query);
  switch (root) {
    case "splash": return <Splash />;
    case "welcome": return <Welcome />;
    case "signin": return <SignIn />;
    case "google": return <GoogleChooser />;
    case "consent": return <Consent />;
    case "tutorial": return <Tutorial />;
    case "tutorial-replay": return <Tutorial replay />;
    case "profiles": return <ProfilePicker />;
    case "profile-add": return <ProfileForm />;
    case "profile-edit": return <ProfileForm id={id} />;
    case "family": return <FamilyManage />;
    case "home": return <HomeScreen />;
    case "cases": return <CasesScreen />;
    case "history": return <HistoryOverview />;
    case "history-reports": return <ReportHistory />;
    case "notifications": return <Notifications />;
    case "chat": return <NewCaseChat />;
    case "analysis": return <Analysis id={id} />;
    case "report": return <ReportScreen id={id} tab0={q.get("tab") ?? undefined} />;
    case "pdf": return <PdfPreview id={id} />;
    case "ask": return <AskRohini id={id} />;
    case "book": return <HealthBook />;
    case "meds": return <Meds />;
    case "appts": return <Appointments />;
    case "nearby": return <Nearby />;
    case "second": return <SecondOpinion />;
    case "credits": return <Credits buy={q.get("buy") ?? undefined} auto={q.get("go") === "1"} />;
    case "txns": return <Transactions />;
    case "restore": return <Restore />;
    case "settings": return <Settings />;
    case "account": return <Account />;
    case "privacy": return <Privacy />;
    case "consent-history": return <ConsentHistory />;
    case "export": return <ExportData />;
    case "delete": return <DeleteAccount />;
    case "notif-prefs": return <NotifPrefs />;
    case "language": return <Language />;
    case "help": return <Help />;
    case "ops": return <Ops />;
    default: return <HomeScreen />;
  }
}

/** The same gates the real app will apply: sign in -> consent (once) -> tutorial (once) -> choose a profile. */
function effectiveRoute(route: string, s: ReturnType<typeof useApp>["s"]): string {
  const root = route.split("/")[0].split("?")[0];
  if (PUBLIC.includes(root)) return route;
  if (!s.signedIn) return "welcome";
  if (root === "consent") return route;
  if (s.consent.length === 0) return "consent";
  if (root === "tutorial" || root === "tutorial-replay") return route;
  if (!s.tutorialDone) return "tutorial";
  if (!s.profileChosen && !["profiles", "profile-add", "profile-edit"].includes(root)) return "profiles";
  return route;
}

function Inner() {
  const { s, route } = useApp();
  const [tools, setTools] = useState(false);
  const eff = effectiveRoute(route, s);
  const root = eff.split("/")[0].split("?")[0];
  const inShell = !PUBLIC.includes(root) && !AUTHING.includes(root) && root !== "profiles" && !root.startsWith("profile-");
  const body = <Router route={eff} />;
  return (
    <MotionConfig reducedMotion="user">
      <div className="rdp" data-theme={s.theme}>
        <div className="banner" role="banner">
          <span className="dot" aria-hidden />ROHINI AI 2.0 — DESIGN PREVIEW<span className="sp" />
          <span style={{ textTransform: "none", letterSpacing: 0, fontWeight: 500, opacity: 0.8 }} className="sm-hide">Fictional data · simulated behaviour</span>
          <button onClick={() => setTools(true)} aria-label="Open preview tools"><Wrench size={13} style={{ display: "inline", marginRight: 6 }} />Preview tools</button>
        </div>
        <div className="viewport">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div key={eff} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }} style={{ display: "flex", width: "100%", minHeight: 0, position: "relative", flex: 1 }}>
              {inShell ? <AppShell route={eff} bare={BARE.includes(root)} detail={!TAB_ROOTS.includes(root)}>{body}</AppShell> : <div className="main" style={{ width: "100%", maxWidth: 1280, minHeight: 0, display: "flex", flexDirection: "column" }}>{body}</div>}
            </motion.div>
          </AnimatePresence>
          {s.toast && <div className="toast" role="status">{s.toast.text}</div>}
          <AnimatePresence>{tools && <DevPanel onClose={() => setTools(false)} />}</AnimatePresence>
        </div>
      </div>
    </MotionConfig>
  );
}

export function PreviewApp() {
  return <AppProvider><Inner /></AppProvider>;
}
