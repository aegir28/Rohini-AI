# Rohini AI: launch plan and marketing plan

Written 2026-11-12. Built from your 29-second "Coming soon" video and what is actually in this repo (Play listing, credits, readiness gates).
Plain words first, details after.

## 0. The 60-second version

1. **What you are launching:** an Android app (India first, English + Hindi) that reads a person's medical reports and gives a simple
   summary plus questions to ask their doctor. Tagline from your video: *"Help your doctor help you."* First report free, then ₹99 / ₹499 / ₹1,399.
2. **The one thing that decides the date:** the repo's own go-live record says **NOT APPROVED**. The app runs on **synthetic data only**, the AI
   provider is **not** approved for zero data retention, there has been no clinician accuracy test, and the in-app Privacy/Terms are drafts.
   So you cannot honestly tell the public "upload your real reports" yet. This plan therefore has **two stages**: (A) *build the audience now*
   with your video, (B) *open to real users only after the gates in section 3 are green.*
3. **Marketing, simply:** post the video everywhere this week → collect a waitlist → run a 14-day closed test with real testers (Google requires
   it anyway) → launch in one city/community first → grow through family WhatsApp sharing and doctor/clinic trust, not big ad spend.
4. **Never say:** diagnose, detect, cure, accurate, clinically proven, "AI doctor". Always say: *preparation tool, not a doctor.*

---

## 1. What your video does (and small fixes)

The 29 s vertical (1080x1920) video, scene by scene:

| Time | What it shows | Message |
|---|---|---|
| 0-2 s | Logo appears | brand |
| 2-6 s | Home screen "Good evening, Riya", floating report fragments | "Confusing medical report? **Confused?**" |
| 6-9 s | Attach reports button highlighted | "Just upload it to Rohini AI. **Upload**" |
| 9-13 s | Specialist constellation (Radiology, Haematology, Cardiology...) | "Many AI specialists review your case together. One simple **Review**" |
| 13-22 s | Report cards: red "see a doctor today" banner, Fact / Uncertain / Missing tags, "6 questions to ask your doctor" | "Real-life examples, not medical jargon. And exactly what to ask your doctor. **Understand**" |
| 22-25 s | Hindi/Hinglish chat | "Ask anything about your case. **Ask**" |
| 25-29 s | Logo, four feature pills | "Coming soon. Follow for launch updates. A second-opinion preparation tool. Not a replacement for a doctor." |

**It is a good teaser.** Problem → upload → simple answer → doctor questions → Hindi → coming soon. Safe disclaimer is on the last frame.

Fixes I would make before you spend money pushing it (v1.1, 10 minutes in your editor):
- **Disclaimer is only on the last 3 seconds and small.** Add "Not a doctor" as a persistent bottom caption, especially for Instagram/YouTube Shorts where people drop off early.
- **No call to action on screen.** "Follow for launch updates" needs a handle or link ("Join the waitlist: link in bio").
- **Cards show "Save PDF" and "WhatsApp" buttons.** The Android app's in-app text does not list PDF export as a feature; make sure the shipped app really has both, or blur those buttons.
- **"12 credits · Add" on the home screen.** In Android release 1 the app shows no prices/credits, and the product calls them "reports." Re-record or crop if you can.
- **Add captions/subtitles in English and Hindi.** Most people watch muted. Make a **Hindi-captioned version** as a second file; it will likely outperform the English one in India.
- Add a 1-second end card with the Play badge once the app is live.

---

## 2. Who it is for (so every post speaks to one person)

**Primary:** adult children (28-45, urban/semi-urban India) managing a parent's reports and prescriptions, often over WhatsApp, often not
understanding the lab values. Emotional job: *"I don't want to walk into the doctor's room confused, and I want to ask the right questions."*
**Secondary:** patients with a chronic condition collecting many reports (thyroid, diabetes, cardiac, knee/MRI); people about to get a second opinion before a procedure.
**Trust amplifiers (not the user):** family doctors, pharmacists, small clinics, patient communities.

Why it fits: it supports multiple family members ("For: Me / Maa / Papa"), Hindi + English, and a ₹99 price that is below a consultation fee.

---

## 3. Launch plan (stages and gates)

Today is 12 Nov 2026. Dates below are *targets*, each blocked by the gate named. Do not skip a gate to hit a date.

### Stage A: "Coming soon" (now to ~3 Dec): build the audience, no real data
| When | Action | Owner |
|---|---|---|
| This week | Make video v1.1 (fixes above) + Hindi-captioned cut. Create one handle on Instagram, YouTube, X, LinkedIn, Facebook; same name everywhere. | You |
| This week | One-page waitlist site (name, email/WhatsApp number, "who do you help: me / parent / both"). Add a plain disclaimer and a consent line for contacting them. | You |
| This week | Post the video on all channels with "Join the waitlist". Pin it. | You |
| Week 2 | Start the Google Play developer account verification now (it is slow). Publish a real privacy policy + account-deletion page (needs counsel; see gate 13). | You + counsel |
| Weeks 1-3 | 3 posts/week: one "confusing report explained" (fictional example), one behind-the-scenes, one "what to ask your doctor" tip. | You |
| Goal | **300-500 waitlist sign-ups**, **30+ people who agree to be closed testers.** | |

### Stage B: Closed test (about 14 days, needs 12+ testers; Google requires it for new personal accounts)
- Upload `app-release.aab` to Play Console closed testing (steps in `play-console-checklist.md`).
- Invite 20-30 testers from the waitlist. **Use synthetic/sample reports only** until Stage C gates are met.
- Collect feedback in a simple form: did the summary make sense? were the questions useful? anything wrong or scary?
- Read Google's pre-launch report; fix crashes.

### Stage C: Gates before any REAL patient data (from `docs/production-readiness/README.md`)
These are the blockers, in order of how long they take. Start them now in parallel; they, not marketing, set the public launch date.
1. **OpenAI zero-data-retention approval** (gate 11, BLOCKED). Without it, real reports must not go to the provider. Alternative: a provider/region you can contract with.
2. **Clinician-led accuracy check** (gate 3, NOT_TESTED). Get 1-2 registered doctors to review ~30-50 outputs and sign off on safety. This is also your best marketing asset ("reviewed by doctors" is only sayable once true).
3. **Legal sign-off** (gates 12-13): DPDP privacy policy, consent, data deletion/export, grievance contact, and counsel's view on whether it is regulated software. Replace draft in-app Terms/Privacy.
4. **Security review/pen-test** (gate 15) and a **backup restore drill** (gate 17).
5. **Cost check:** run `launch_check.py` on live keys to learn the real rupee cost per report. It is "not measured" today, and your ₹99 price needs margin over it.
6. **Owner approval** (gate 20) and a staged rollout plan.

### Stage D: Public launch (earliest realistic: mid/late December, only if Stage C is green; otherwise slip, don't cut corners)
- Play production, **staged rollout 10% → 50% → 100%** over about a week.
- **Soft launch to the waitlist first** (day 1-3), then public announcement.
- Launch week assets: launch video (same as teaser with real screens + Play badge), founder post, 3 doctor/clinic outreach messages, 1 press/community post (see below).
- Watch daily: crashes, failed analyses (auto-refund works), support email, any harmful or confusing output reported by users. Have a **kill switch plan**: turn off analysis and show a maintenance message if something unsafe appears.

### Stage E: After launch
- Week 2-4: fix top 5 complaints, ship 1.1. Ask happy users for a Play review (in-app prompt after a good report).
- Month 2: decide on Release 2 (paid plans in the app via Google Play Billing, per `android-second-release.md`). **Release 1 shows no prices in the app**, so in-app marketing of price is not allowed; price can only be communicated outside the app and only where policy allows, so check with counsel/Play policy.

### Launch checklist (one glance)
- [ ] Handles + waitlist live
- [ ] Video v1.1 (+Hindi) posted
- [ ] Play developer account verified
- [ ] Privacy + deletion pages public
- [ ] Closed test running with 12+ testers for 14 days
- [ ] ZDR / provider decision made
- [ ] Doctor review done
- [ ] Legal sign-off
- [ ] Security + restore drill
- [ ] Real cost per report measured, price confirmed
- [ ] Support email + grievance contact live
- [ ] Owner go decision recorded

---

## 4. Marketing plan

### Positioning (one sentence)
**"Rohini AI turns your confusing medical reports into plain language and the right questions to ask your doctor. It prepares you; it never replaces your doctor."**

Pillars (same four as your video): Many AI specialists · One simple answer · Real-life examples · Know what to ask your doctor.
Extra proof points you can use truthfully today: Hindi + English, family profiles, first report free, delete your data any time, every claim is checked against the source document.

### Message rules (compliance, also protects you from Play removal)
- ✅ "Understand your report", "questions to ask your doctor", "preparation tool", "not a doctor", "first report free".
- ❌ "diagnose", "detect", "cure", "accurate", "clinically proven", "AI doctor", "replace your doctor", any disease-curing or testimonial claims, price inside the Play listing/app (release 1).
- Every post/ad: include "Not a replacement for a doctor." Never show real patient data; use fictional examples only (like your video's Riya).

### Channels (ranked for India, low budget)
1. **Instagram Reels + YouTube Shorts** (your 9:16 video is made for these): 3-4 Reels/week.
2. **WhatsApp**: the real growth engine. Make a one-tap "Share with family" message and a WhatsApp Channel for updates. Families forward health things to each other.
3. **Facebook groups / Reddit / Quora** for chronic-condition and caregiver communities. Help first, mention app second; follow group rules.
4. **LinkedIn / X**: founder story, building in public, the safety-first approach (good for press and doctors).
5. **Doctors, pharmacists, small clinics**: a one-page handout/QR: "Patients can use this to prepare for visits." Doctors like patients who arrive with organised questions. Offer free access and ask for feedback, not endorsements (an endorsement needs legal review).
6. **Local launch**: pick one city (where you have contacts) for the first 500 users: housing societies, RWAs, senior-citizen groups, a hospital-adjacent pharmacy.
7. **Paid ads**: hold until retention is proven. If used, ₹500-1,000/day on Meta/YouTube to the Hindi cut, with a hard cap, and Play-compliant health ad policies checked first.

### Content plan (first 4 weeks, 3-4 posts/week)
| Type | Example (all fictional data) |
|---|---|
| "Confusing report" explainer | "WBC 13,800 — what does it mean? What to ask your doctor." |
| Questions to ask | "5 questions to ask before a knee MRI follow-up" |
| Family angle | "Papa's reports on WhatsApp in 12 PDFs? Here's how to prepare for his appointment." |
| Hindi short | Same explainers in Hindi/Hinglish, no jargon |
| Trust / safety | "What Rohini AI will never do: diagnose, prescribe, say stop your medicine." |
| Behind the scenes | "How 51 specialist checks are verified against your document" (keep it simple) |
| Waitlist / launch countdown | testers wanted, launch date once real |

### Pricing message (outside the app, once live)
"Your first report is free. After that, ₹99 for one report, ₹499 for three, ₹1,399 for ten. One-time, no subscription." Rupee prices include GST. Verify the final wording with Play policy since release 1 hides prices in-app.

### Referral idea (later, not at launch)
"Give a family member a free report" (they get 1 free, you get 1 free). Needs backend work and a fraud check; schedule after Release 2.

### Targets & metrics
| Stage | Goal |
|---|---|
| Waitlist (by early Dec) | 300-500 sign-ups |
| Closed test | 12+ active testers, ≥70% say the summary was clear |
| Launch month | 1,000 installs, 40% complete a first report, ≥25% return in 7 days |
| Quality | 0 unsafe outputs reaching users unflagged; failed-analysis rate <5% (auto-refund covers the rest) |
| Revenue (month 2+) | 5-8% of active users buy a pack; check margin vs. real cost per report |
Track: waitlist conversion, install → upload → report completed → question list copied/shared, day-7 return, refund rate, support tickets.

### Budget (lean, rough)
- Month 1: ₹0-5,000 (tools, a Hindi voice/caption pass, handouts).
- Month 2: ₹15,000-30,000 if retention is healthy (small paid test + one clinic/RWA event).
- Keep ads off until the product is cleared for real data.

### Risks to the marketing (and what to do)
| Risk | Response |
|---|---|
| Users think it is a doctor | Persistent "not a doctor" caption on every asset |
| A wrong/scary output goes viral | Doctor review before launch, safety banner, kill switch, fast public correction |
| Privacy worry | Publish the privacy policy plainly; show delete-my-data; do not claim "zero retention" until verified |
| Play rejects health claims | Follow listing rules in `play-store-listing.md` / `disclaimer-check.md` |
| Selling before it is allowed for real data | Do not run "download now" until Stage C is green |

---

## 5. Your next 7 days

1. Edit the video v1.1 (persistent disclaimer, waitlist CTA, Hindi captions) and export English + Hindi.
2. Create handles + a one-page waitlist (a Google Form is fine to start).
3. Post the video on Instagram, YouTube Shorts, LinkedIn, X and WhatsApp status.
4. Start Google Play developer verification; start the privacy-policy/legal review.
5. Decide the data-provider path (ZDR approval or an alternative) and book 1-2 doctors for the accuracy review.
6. Write down your decision date for "public launch yes/no" after Stage C.
7. Tell me if you want me to build the waitlist page, the Hindi captions, a 30-day post calendar, or the WhatsApp share message.
