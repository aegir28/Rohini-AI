/**
 * Public information pages. Plain, honest text only.
 *
 * Rules: no invented people, partners, credentials, certificates, prices, user numbers, testimonials or approvals.
 * The operator's details below are the owner's own; the full Privacy Policy, Terms and account-deletion pages are in
 * docs/legal/ and say the same things at greater length.
 */
import { BRAND } from "@/config/brand";

export const OWNER_INPUT = "Not yet provided by the business owner.";
const OPERATOR = "Akshat Gupta, trading as Rohini AI, Whitefield, Bengaluru, Karnataka, India";
const CONTACT_EMAIL = "ai.rohinicorp@gmail.com";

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
        paragraphs: [`${N} is run by ${OPERATOR}.`, `Questions: ${CONTACT_EMAIL}`],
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
          "This service has not been clinically validated and is not approved as a medical device. Use it to prepare for a visit to a doctor, never in place of one.",
        ],
      },
    ],
  },
  {
    slug: "privacy",
    title: "Privacy notice",
    summary: "What we collect, why, who else handles it, and your choices.",
    sections: [
      {
        heading: "Who is responsible",
        paragraphs: [
          `${OPERATOR}, is responsible for your data. Privacy questions and complaints: ${CONTACT_EMAIL}.`,
          "This is a short version. The full Privacy Policy is on our public page, and says the same things at more length.",
        ],
      },
      {
        heading: "What we collect, and why",
        paragraphs: [
          "Your account: you sign in only with Google. We receive the email address and name Google gives us, and the display name you choose. We never see your Google password.",
          "Your records and cases: the documents and photos you upload, what you type into a case, records you add for family you look after, and what we make for you (summary, report, chat, questions). This is to prepare what you asked for.",
          "Nearby clinics: only when you tap Show nearby care, your phone's location is sent to our server to sort the list by distance. It is not saved to your account and not written in our logs.",
          "Clinics and appointments: when you ask for an appointment we share with that clinic the day and time you chose, the name or phone ending you typed, and, only if you attach it, your case report. The clinic never sees your email or phone. A case you send stays open to that clinic for up to 60 days.",
          "Notifications: if you allow them, a device token and your language, so we can tell you a summary is ready or an appointment has an answer. Notices carry no health details.",
          "Purchases: Google Play handles payment; we never see card or UPI details. We keep the order number, amount, date and your report balance.",
          "Technical records: the time, page path and result of each request, never the details you sent. We use no advertising or analytics tools, and we do not sell your data.",
        ],
      },
      {
        heading: "Who else handles it",
        paragraphs: [
          "Supabase keeps your account, cases and files in private storage (Tokyo, Japan). Render runs our server (Singapore). n8n Cloud coordinates the steps of an analysis. An AI model provider reads text taken from your documents, after names and contact details are removed, to prepare the report. Google handles notifications and purchases.",
          "Some of these services run outside India. You understand your information may be processed there.",
        ],
      },
      {
        heading: "How long we keep it",
        paragraphs: [
          "While your account exists. You can delete a case, or your whole account in Settings, Storage and data. Deleted data leaves our live systems straight away; provider backups are deleted within 30 days.",
          "After you delete your account we keep only an anonymous record of paid purchases, for as long as accounting and tax law require.",
        ],
      },
      {
        heading: "Your rights",
        paragraphs: [
          `You can see and correct your details in the app, delete cases and your account, switch off notifications and refuse location. You may also ask us for a summary of your data, ask us to correct or erase it, and name someone to act for you. Write to ${CONTACT_EMAIL} from your account email. We reply within 7 days. If you are not satisfied, you may complain to the Data Protection Board of India.`,
          "The app is for people aged 18 and over. A parent or guardian may add a child's records.",
        ],
      },
    ],
  },
  {
    slug: "terms",
    title: "Terms of use",
    summary: "The rules for using Rohini AI.",
    sections: [
      {
        heading: "What this is, and is not",
        paragraphs: [
          `${N} helps you understand your own medical records and prepare questions for a qualified doctor. It is not a doctor, does not diagnose, prescribe or treat, and is not an emergency service. Its reports are made by AI and can be wrong.`,
          "Do not rely on any output for a medical decision, and never start, stop or change a medicine because of it. In an emergency call 112 or 108.",
        ],
      },
      {
        heading: "Who may use it, and how",
        paragraphs: [
          `You must be 18 or older. A parent or guardian may add a child's records. Add another person's records only if you are allowed to. These terms are between you and ${OPERATOR}.`,
          "Keep your sign-in private and give correct information. Do not upload anything illegal or that you have no right to share, try to break or copy the service, reach other people's data, or post false information about a clinic. We may suspend an account that does.",
        ],
      },
      {
        heading: "Reports, pricing and refunds",
        paragraphs: [
          ...(process.env.NEXT_PUBLIC_TARGET === "app"
            ? [
                "Each account starts with a report included. One report pays for one analysis of a case. More reports can be bought through Google Play at the price Google shows you before you pay.",
                "If an analysis does not finish, the report for it is returned automatically. Reports are not money and cannot be withdrawn. Refunds follow Google Play's refund rules.",
              ]
            : [
                "Each account starts with 1 free report. One report pays for one analysis of a case. More reports can be bought as one-time plans, paid through Razorpay in rupees or dollars. The price is shown before you pay.",
                "If an analysis does not finish, the report for it is returned automatically. Reports are not money and cannot be withdrawn.",
              ]),
        ],
      },
      {
        heading: "Clinics, doctors and appointments",
        paragraphs: [
          "Clinics, hospitals, labs and doctors in the app are independent. We check a clinic's phone number before listing it, but we do not provide medical care and are not responsible for any clinic's care, advice, fees or conduct.",
          "An appointment in the app is a request. It is confirmed only when the clinic says so. A clinic can open a case only if you send it.",
          "If you register a clinic you confirm that your details are true and that you hold any licence your work needs. New clinics get a free trial of 30 days, once, then a flat monthly plan (never a fee per patient). We may hide or remove a listing that patients report or that we find inaccurate.",
        ],
      },
      {
        heading: "Our responsibility, changes and law",
        paragraphs: [
          "We work to keep the service safe and available, but it is provided as it is. As far as the law allows, we are not responsible for decisions you make using it, errors in AI output, interruptions, or what a clinic does. Nothing here limits rights you cannot lose by law.",
          `We may change these terms or the service and will tell you about important changes in the app. You can stop any time and delete your account in Settings. These terms follow the laws of India, and the courts at Bengaluru can hear disputes. Questions: ${CONTACT_EMAIL}.`,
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
            ? "Does it cost anything? Every account starts with a report included. More reports can be bought through Google Play; the price is shown before you pay."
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
          `Support email: ${CONTACT_EMAIL}`,
          `Grievance contact: Akshat Gupta, ${CONTACT_EMAIL}. We reply within 7 days.`,
          `Address: ${OPERATOR}.`,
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
          `You can delete a case, or your whole account, from inside the app. To see, correct or erase your data, write to ${CONTACT_EMAIL} from your account email and we will reply within 7 days.`,
        ],
      },
    ],
  },
];

export const PUBLIC_SLUGS = PUBLIC_PAGES.map((p) => p.slug);
export const pageBySlug = (slug: string) => PUBLIC_PAGES.find((p) => p.slug === slug);
