# Requirements list: CA, lawyer, doctors (prepared 2026-12-12)
STATUS: nothing has been sent to any CA, lawyer or doctor. No CA is engaged yet. This is the list to hand over. Not tax or legal advice.

## A. Chartered Accountant (CA)
Facts they will ask you for: entity form (sole proprietorship?), PAN type, registered address (privacy page says Bengaluru; Udyam is Madhya Pradesh), bank account used, other employment, Udyam UDYAM-MP-23-0323710 (registered 2026-11-18).
1. Entity and registrations: confirm entity form; GST registration needed now or only at threshold (digital services/OIDAR rules may not allow the small-supplier exemption); GSTIN; TAN; PAN type.
2. GST on patient packs (Rs 99 / 499 / 1,399, GST-inclusive): rate (18% assumed), who collects/remits when sold via Google Play, how Play-collected GST is reported, invoicing duty, terms-page tax wording.
3. GST on clinic plan (Rs 1,999 placeholder): inclusive or exclusive, SAC code, rounding, invoice format, then set `tax_confirmed` in billing settings; manual invoices for first clinics.
4. Google Play fee tier (10/15/30%) and how the fee and its GST are booked.
5. TDS on doctor-reviewer fees (professional fees, section 194J / new section 393(1); Rs 50,000 threshold; no-PAN rate), TAN, deposit by 7th, quarterly returns.
6. Advance tax (15 Jun/Sep/Dec/Mar), GST returns (GSTR-1, 3B), income tax return date, books and bookkeeping tool.
7. Payments flow: Play payouts to bank, refunds/voided purchases treatment, any foreign AI-provider invoices (import of services, reverse charge).
8. Budget items to book: SMS DLT registration (about Rs 5,900, only if SMS built), Play developer fee, domain, hosting (Supabase Pro, Render), lawyer and doctor fees.
9. Financial inputs for the model: cash balance, monthly budget, doctor-reviewer fee per review, runway.
Source: company/finance/compliance-calendar.md, founder-queue items 13, 17, 29.

## B. Lawyer (counsel): send Tier 1 first (company/legal/documents-to-send-counsel.md)
Documents: lawyer-brief.md, privacy policy, account-deletion page, claims-audit.md, registry/release_gates.yaml, Play store listing; Tier 2 on engagement (reviewer agreement, Data Safety, billing docs, consent text).
Questions (lawyer-brief.md section 6): 6.1 DPDP Act 2023 + Rules (consent notice, children's data, rights, breach, fiduciary duties); 6.2 CDSCO medical-device software status; 6.3 NMC doctor endorsement and advertising limits; 6.4 telemedicine guidelines (are we outside them); 6.5 consumer protection and ASCI claims; 6.6 payments, credits, refunds, GST; 6.7 cross-border transfer to AI provider and hosts; 6.8 retention and deletion; 6.9 clinic agreement; 6.10 reviewer agreement and fees; 6.11 liability, insurance, terms of use; 6.12 trademark "Rohini AI"; 6.13 process.
Also: Play Store policy on selling subscriptions to clinics; remove [LAWYER REVIEW] marks only after sign-off.
Gates tied to counsel: legal_regulatory_review, consent_and_notice, retention_deletion_backup, hosting_subprocessor_terms.

## C. Doctors
Clinical lead: one registered doctor (name + NMC number) to sign validation and clinical oversight.
Reviewing doctors (3+): MBBS or higher, active NMC/state council registration verified on the public register, in current practice; first wave general/internal medicine, diabetes/endocrinology, cardiology; later paediatrics, gynaecology, orthopaedics, radiology, clinical pharmacology.
Time: about 4-6 hours over 2 weeks for 10 reports plus a 30-minute debrief. Pay: fixed fee per review set, paid by founder after counsel confirms structure; no equity or referral rewards. Not asked: endorse, appear in marketing, treat anyone, recruit patients. Conflicts disclosed.
They get: 24 synthetic review packets, review sheet, reviewer agreement (draft, counsel to finalise). Gates: clinical_validation, registered_clinician_oversight, modality_validation.
Source: company/doctor-validation/*.
