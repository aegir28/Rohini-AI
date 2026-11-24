# Compliance calendar (NOT legal or tax advice: every line is "verify with a CA")

Prepared 2026-11-23 by finance-analytics from web search summaries (mostly third-party blogs, not official portals). No
filing, registration or payment is made by a bot. Entity form (sole proprietorship or other) is **unconfirmed**
(`company/founder-queue.md` item 13) and changes almost every line below. Udyam: UDYAM-MP-23-0323710, registered 2026-11-18
(`company/README.md`).

| Topic | What the sources say | Source (search 2026-11-23) | Status / action |
| --- | --- | --- | --- |
| GST registration threshold | Services-only supplier: aggregate turnover above INR 20 lakh (INR 10 lakh in special category states). State list varies between sources; Madhya Pradesh not confirmed either way | tallysolutions.com/gst, razorpay.com/learn/gst-registration-limits, cleartax.in (blogs) | VERIFY WITH A CA. Status: unknown whether registered. |
| GST on digital services (OIDAR) | Sources say OIDAR supplied to Indian consumers is taxed at 18% and the small-supplier exemption may not apply to some online-service suppliers; Google says that for Play Billing sales it calculates, collects and remits GST as marketplace and invoices GST on its own service fee | india-briefing.com OIDAR article; Google Play tax documentation (support.google.com, German page via search) | VERIFY WITH A CA whether Rohini AI must register before reaching the threshold, and how Play-collected GST is reported. Prices are GST-inclusive in `docs/credits.md`; the terms page still says tax details are not confirmed. |
| GST on Razorpay web sales | If the web channel is ever used, the supplier invoices and remits GST | n/a | CA |
| GST on the clinic plan (INR 1,999 placeholder) | Inclusive or exclusive is undecided | `docs/launch/clinic-onboarding.md` | Owner to confirm price and GST wording |
| Udyam | Registered. Whether any renewal or annual update is needed was not confirmed by search (belief: registration does not expire; unverified) | Udyam portal (not fetched) | Verify on the Udyam portal |
| TDS on doctor-reviewer fees | Professional fees: section 194J at 10%, threshold INR 50,000 per year from 1 April 2025 (sources differ whether per payee category or aggregate). From 1 April 2026 the Income-tax Act 2025 renumbers it to section 393(1); sub-clause labels conflict between sources. No-PAN rate reported as 20% | paytm.com, cleartax.in, caclubindia.com (blogs); incometaxindia.gov.in page only confirms the 1961 heading | VERIFY WITH A CA. Likely needs a TAN (belief, unverified) before the first deduction. Reviewer contracts are lawyer-drafted and unsigned; nothing may be paid by a bot. |
| TDS deposit | By the 7th of the following month | eztax.in, india-briefing.com compliance calendars | CA |
| TDS return | Quarterly; 31 July confirmed for Q1 FY26-27, other quarters (31 Oct, 31 Jan, 31 May) are common knowledge, unconfirmed | taxscan / caclubindia calendars | CA |
| Advance tax | 15 June, 15 September, 15 December, 15 March (15% / 45% / 75% / 100% cumulative for non-presumptive taxpayers). Presumptive-scheme and small-liability rules differ | Zoho Books academy, incometaxindia.gov.in advance tax FAQ | CA; depends on entity form |
| GST returns (if registered) | GSTR-3B by the 20th; QRMP filers by the 22nd or 24th by state; GSTR-1 by the 11th (unconfirmed) | eztax.in calendar | CA |
| Income tax return | 31 July for non-audit cases, 31 October if audited (common knowledge, unconfirmed) | n/a | CA |
| SMS DLT registration | About INR 5,900 incl. GST one-time for a principal entity (vendor blogs) | smsgatewayhub.com, vendor blogs | Needed only if SMS reminders are built; budget item |
| DPDP, health data, doctor rules | Out of scope here; see `company/legal/` | | Counsel |

Rows for the CA to fill: registered? / GSTIN / TAN / PAN type / filing frequency / who files / next due date.
