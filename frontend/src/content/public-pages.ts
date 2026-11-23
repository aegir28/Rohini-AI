/**
 * Public information pages. Plain, honest text only.
 *
 * Rules: no invented people, partners, credentials, certificates, prices, user numbers, testimonials or approvals.
 * Anything the business owner has not supplied is shown as OWNER_INPUT, never filled in with a guess.
 */
import { BRAND } from "@/config/brand";

export const OWNER_INPUT = "Not yet provided by the business owner.";

export interface InfoSection {
  heading: string;
  paragraphs: string[];
}
export interface InfoPage {
  slug: string;
  title: string;
  summary: string;
  sections: InfoSection[];
}

const N = BRAND.name;

export const PUBLIC_PAGES: InfoPage[] = [
  {
    slug: "about",
    title: `About ${N}`,
    summary: `What ${N} is, and what it is not.`,
    sections: [
      {
        heading: "What it is",
        paragraphs: [
          `${N} is software that helps you understand your own medical records and prepare questions for a qualified doctor.`,
          "It reads the documents you add, shows what they say with the page they came from, and points out what is unclear or missing.",
        ],
      },
      {
        heading: "What it is not",
        paragraphs: [
          `${N} is not a doctor. It does not diagnose, prescribe or treat. It is not an emergency service.`,
          "Its reports are produced by AI. They have not been reviewed by a registered medical practitioner unless a page says so.",
        ],
      },
      {
        heading: "Company details",
        paragraphs: [`Registered company name and address: ${OWNER_INPUT}`, `Clinical advisers and partners: ${OWNER_INPUT}`],
      },
    ],
  },
  {
    slug: "how-it-works",
    title: "How it works",
    summary: "From your documents to a plain-language summary.",
    sections: [
      {
        heading: "Steps",
        paragraphs: [
          "1. You describe what you want to understand and add your reports.",
          "2. The software reads each document. If a document or part of it cannot be read, it tells you. It does not guess.",
          "3. Many AI reviewers, one for each medical area, look at the same records. If one of them cannot finish, the report says so.",
          "4. A separate AI step makes its own first assessment before it sees the reviewers, then compares the two and keeps real differences visible.",
          "5. You get a short summary, what is unclear, and questions to ask your doctor.",
        ],
      },
      {
        heading: "Limits",
        paragraphs: [
          "Agreement between AI reviewers does not make something true. Always ask a qualified doctor.",
          "Please do not start, stop or change any medicine because of this report.",
        ],
      },
    ],
  },
  {
    slug: "limitations",
    title: "Medical and AI limitations",
    summary: "Please read this before you use the service.",
    sections: [
      {
        heading: "Not medical advice",
        paragraphs: [
          `${N} gives information to help you prepare for a doctor visit. It is not a diagnosis, a prescription or treatment advice.`,
        ],
      },
      {
        heading: "AI can be wrong",
        paragraphs: [
          "AI can miss things, misread a document, or sound sure when it should not. Photos and handwriting are hard to read.",
          "When the software cannot read something, it says so. A missing item in the report does not mean it is absent from your records.",
        ],
      },
      {
        heading: "Emergencies",
        paragraphs: ["If you think this is an emergency, call 112 or 108, or go to the nearest hospital. Do not wait for a report."],
      },
      {
        heading: "Validation status",
        paragraphs: [
          "This service has not been clinically validated. Rohini AI is a preparation tool, not a medical service. Use it to prepare for a visit to a doctor, never in place of one.",
        ],
      },
    ],
  },
  {
    slug: "privacy",
    title: "Privacy notice",
    summary: "How your information is handled.",
    sections: [
      {
        heading: "Current status",
        paragraphs: [
          "This page is a working summary of how the software is built. It is not yet a final legal privacy notice.",
        ],
      },
      {
        heading: "What the software does",
        paragraphs: [
          "Documents are kept in private storage and are not shown to other users. You choose whether to send a case to a clinic. Our service providers process your data as described in the Privacy Policy.",
          "We try to remove names and contact details before text is sent to an AI provider. This may not catch everything, so please do not type names or phone numbers into notes.",
          "Logs hold codes and counts, not medical content.",
          "You can delete a case. Deleting removes the files and the case records. Backups age out on the provider's schedule.",
        ],
      },
      {
        heading: "To be completed before real use",
        paragraphs: [
          `Data fiduciary name and grievance officer: ${OWNER_INPUT}`,
          "Written agreements and retention settings with every service provider, reviewed by qualified legal counsel.",
          "Final consent wording under India's Digital Personal Data Protection Act, 2023 and its Rules, as advised by counsel.",
        ],
      },
    ],
  },
  {
    slug: "terms",
    title: "Terms of use (draft)",
    summary: "Draft terms of use.",
    sections: [
      {
        heading: "Draft",
        paragraphs: [
          "These terms are a draft and have not been reviewed by counsel. They will be replaced before any public launch.",
          "Do not rely on any output for a medical decision. Always ask a qualified doctor.",
        ],
      },
      {
        heading: "Reports, pricing and refunds",
        paragraphs: [
          ...(process.env.NEXT_PUBLIC_TARGET === "app"
            ? [
                "Each account starts with a report included. One report pays for one analysis of a case. A way to add more is coming soon.",
                "If an analysis does not finish, the report for it is returned automatically. Reports are not money and cannot be withdrawn.",
              ]
            : [
                "Each account starts with 1 free report. One report pays for one analysis of a case. More reports can be bought as one-time plans, paid through Razorpay in rupees. The price is shown before you pay.",
                "If an analysis does not finish, the report for it is returned automatically. Reports are not money and cannot be withdrawn.",
                "Taxes and invoicing details will be shown here once the business owner has confirmed them.",
              ]),
        ],
      },
    ],
  },
  {
    slug: "faq",
    title: "Questions and answers",
    summary: "Short answers to common questions.",
    sections: [
      {
        heading: "Common questions",
        paragraphs: [
          "Is this a doctor? No. It helps you prepare for one.",
          process.env.NEXT_PUBLIC_TARGET === "app"
            ? "Does it cost anything? Every account starts with a report included. A way to add more is coming soon."
            : "Does it cost anything? Every account starts with 1 free report. One report pays for one analysis, and more can be bought as one-time plans; the price is shown before you pay.",
          "What if a document cannot be read? The report says which one, and asks for a clearer copy. It does not guess.",
          "Does it prescribe? No. It never tells you to start, stop or change a medicine.",
          "Is the report always right? No. Please check it with a qualified doctor.",
        ],
      },
    ],
  },
  {
    slug: "contact",
    title: "Contact, support and complaints",
    summary: "How to reach us.",
    sections: [
      {
        heading: "Support and complaints",
        paragraphs: [
          `Support email: ${OWNER_INPUT}`,
          `Grievance contact: ${OWNER_INPUT}`,
          "These details will be published only once the business owner has confirmed them. We do not publish placeholder contact details.",
        ],
      },
      { heading: "Urgent medical problems", paragraphs: ["Call 112 or 108. Do not use this service for emergencies."] },
    ],
  },
  {
    slug: "accessibility",
    title: "Accessibility and your data rights",
    summary: "What we aim for, and what you can ask for.",
    sections: [
      {
        heading: "Accessibility",
        paragraphs: [
          "The site is built to work with a keyboard and a screen reader, on phones and desktops. Charts have a text or table version.",
          "No accessibility audit by an outside expert has been done yet. If something does not work for you, please tell us.",
        ],
      },
      {
        heading: "Your data",
        paragraphs: [
          "You can delete a case from inside the app. Requests to see, export or correct data will be handled through the contact route above once it is confirmed.",
        ],
      },
    ],
  },
];

export const PUBLIC_SLUGS = PUBLIC_PAGES.map((p) => p.slug);
export const pageBySlug = (slug: string) => PUBLIC_PAGES.find((p) => p.slug === slug);
