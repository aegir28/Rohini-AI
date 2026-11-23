# Outreach batch 1 (Indore). Result: 0 clinics pass the send test

Checked 2026-11-23 by clinic-partnerships. Nothing sent; nobody contacted. DRAFT only: sending is red and founder-only.

**Send test:** confirmed clinic name + a business email published by the clinic itself (own site, Google Business profile, or its public directory profile as the clinic's contact email) + a source URL.

**Method and limits.** Web search only. Fetches of drlogy.com and eka.care failed (host not allowed in this environment); Practo and DocIndia were blocked earlier. So I could not open any clinic profile page or Google Business listing, and I found no clinic's own website. Search summaries showed addresses and hours but no clinic-published email for any of the 15. I did not guess or construct any address.

## PASS (0)

| Clinic | Verified email | Source URL |
| --- | --- | --- |
| none | none | none |

No ready-to-send emails are included, because every To address would have to be invented. The expanded drafts in `company/outreach-drafts.md` stay unchanged; when an address is verified, fill To, `Akshat Gupta, Founder, Rohini AI`, and signature `ai.rohinicorp@gmail.com`, and replace `<Surname>` only after the registration check.

## Retry 2026-11-23 (second pass): still 0 PASS

Strategies tried: name + contact/email/website searches for rows 1-4, 5-6, 17, 18, 19, 20; site-wide Indore/MP searches for clinics with their own site and a published email; exact-string searches of each candidate email; direct fetches of clinic domains.

Blocker: every fetch of a clinic's own domain failed with host-not-allowed (maharshidiabetesfootcare.whitecoats.com, lifespanindia.com, indoredental.com, medidentclinic.com, drmeetsclinic.in, medicareindore.com, drsapnapatidar08.github.io). Only search summaries were available, and a summary is not a page I opened. No email was seen on a page I could read, so none meets the send test (clinic name + clinic-published email + source URL I confirmed).

Rows 1-20 results: no clinic-published email found for rows 1, 2, 3, 4, 5, 6, 17, 19, 20. Row 18 (Lifespan) is a chain with site lifespanindia.com (per a ZoomInfo listing); contact page not readable. Row 19 has its own site (maharshidiabetesfootcare.whitecoats.com, phone +91-9425062119 per search summary), email not visible. Rows 21-30 not individually searched beyond the above (no own sites seen in results). Rows 5-6: a directory showed himanshukelkar@rediffmail.com, directory-sourced and not clinic-published, so it is NOT used.

**Unconfirmed leads (do NOT send; each appeared in one search summary only, and exact-string searches could not corroborate):**

| Clinic | Address seen in a search summary | Own site (per summary) | Needed to pass |
| --- | --- | --- | --- |
| Rajeshwari Multispeciality Dental Clinic, Palasia | info@indoredental.com | https://indoredental.com/ | Open the site's contact page and confirm |
| Medident Clinic, Goyal Nagar (dental and physician) | two personal-looking Gmail addresses of its doctors | https://medidentclinic.com/ | Confirm on site; decide if a doctor's Gmail counts as a business email |
| Dr. Meet's Clinic (hair/skin; Indore, Bhopal, Jabalpur) | drmeetsclinic@gmail.com | https://drmeetsclinic.in/indore-clinic/ | Confirm on site |
| Medicare Hospital & Research Centre, Old Palasia | medicarehospitalindore@gmail.com | https://medicareindore.com/ | Hospital, not an independent clinic; founder decision |
| Sahaj Hospital; Medista Hospital; Shalby Indore; Jupiter Indore | general hospital addresses | own sites | Hospitals; outside the independent-clinic focus |

I did not add any of these to the tracker as a 40+ row or to the PASS table. Next step needs either network access to those domains (add to the session allow-list) or the founder opening the contact pages by hand.

## FAIL (15): no verified business email

Only emails seen were hello@hexahealth.com (HexaHealth, a booking platform, not the clinic). Do not use it. Rows with a phone shown on a directory are unconfirmed, and no doctor personal numbers should be used.

| Row | Clinic (as listed) | Locality (directory) | Doubts | Recommended founder action |
| --- | --- | --- | --- | --- |
| 1 | Cardio Diabetes Clinic (Dr M. Tilkar) | AB Road, A-27 Nirmala Sadan | Highest score; no number/email shown | Visit (address known) or find the number on its Google Maps listing, call, ask for a business email |
| 2 | Dr Subodh Banzal's Clinic | South Tukoganj, 107 Trade House | Second Vijay Nagar address listed | Call via Google Maps number; evening hours 6-8 pm, so visit then |
| 3 | Dr Chabbra's IDSC (Dr Rohit Chabbra) | South Tukoganj, 204 Manav Trade Centre | Clinic name from a snippet only | Call/visit; confirm name |
| 4 | Dr Pravin Dani's Clinic | EF-7 Scheme 54, Vijay Nagar | "24 hours" claim conflicts | Call/visit |
| 5 | Dr Himanshu Kelkar's Clinic | Scheme 54, Vijay Nagar | May be the same practice as row 6 | Call/visit once for both; ask which entity |
| 6 | Sushrusha Kids Clinic | 101 Sanskar Apt, Scheme 54 | See row 5 | As row 5 |
| 7 | Awadhiya Kids' Clinic | Scheme 74C, Vijay Nagar | Registration MP-12656 seen on third-party page, may be a different Awadhiya; not relied on | Call/visit; check MP Medical Council register |
| 8 | First+Care The Children's Clinic | GH-45 Scheme 54 | Possible two-site group | Call/visit; approach the group if so |
| 9 | Mohan Clinic | Gumasta Nagar, Scheme 71 | Annapurna Nagar conflict; qualification conflict | Visit to confirm address, ask for email |
| 10 | Pancholi Surgical & Medical Clinic | Annapurna Road, Prabhu Nagar | None found | Call/visit |
| 11 | Dr Nishat Gupta | New Palasia | Likely Lifespan Diabetes Clinics (row 18); possible group | Call; confirm entity |
| 12 | Dr Shirish Agrawal | Vijay Nagar | Hospital-affiliated (Apollo/Shalby listings): approach hospital, not doctor alone | Do not email the doctor; hospital contact page via founder |
| 13 | Dr K. G. Gupta's Clinic | 101 Morya Centre, Race Course Rd | None found | Call/visit, evenings 5-7 pm |
| 14 | Dr A. K. Pancholia's clinic | 335 Jawahar Marg, Raj Mohalla | Address conflict (335 vs 336) | Visit to confirm |
| 15 | Super Specialty Baby Clinic (Dr A. Jaiswal) | Royal Glory, Sayaji Square | Unit number conflict | Call/visit |

## Notes and doubts

- Registration (MP Medical Council / NMC) could not be checked for any doctor; those registers were not accessible. No registration numbers recorded as verified.
- All 15 are doctor/clinic listings from directories, not clinic-owned pages. Email from a directory's "email" button is the directory's private channel and is not allowed by `company/launch-plan.md` section 4.
- Suggested path: founder calls rows 1, 2, 3, 13 (solo clinics, highest scores), asks for a business email, then records it here with the source ("told by clinic by phone, date"). Consider whether a phone-given email counts as "publicly listed"; I treat it as not passing, so the CEO should decide.
- To retry web verification, allow drlogy.com, eka.care, practo.com, and Google Maps in the session network settings.
