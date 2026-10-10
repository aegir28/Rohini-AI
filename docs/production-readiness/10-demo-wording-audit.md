# 10. Demo / fictional-data wording audit and what may change

No wording was changed for production: the release gate is closed, so every restriction stays. Classes:
**P** = preview/development only (keep), **M** = public marketing (change at launch), **C** = production
patient-facing copy (replace with approved text at launch), **K** = code/doc comment.

| Where | Text | Class | Action now | At launch |
|---|---|---|---|---|
| `i18n/en.ts` `banner.demo`, `banner.short`; `layout`'s safety banner (BRAND.isDemo) | "Demo — use fictional information only. Do not upload real medical records." | C | Keep | Replace with approved limitations banner |
| `safety-banner.tsx` (new) | "Preview build: sample data only…" shown in any non-production build | P | Added; always on for previews | Keep |
| `config/brand.ts` `isDemo: true` | flag | K | Keep. Not flipped to hide a banner | Set false only when the gate opens |
| `signup/page.tsx`, `welcome/page.tsx` consent line | "I understand this is a demo… fictional information only" | C | Keep | Replace with counsel-approved consent text |
| `(public)/layout.tsx` footer | "Demo built on fictional data." | M | Keep | Replace |
| `content/public-pages.ts` (privacy, limitations, faq, terms) | "fictional data only", "not clinically validated" | M | Keep; each is true today | Rewrite with approved content; keep validation status honest |
| `cases/[caseId]/report/page.tsx` | "Demo on fictional data." | C | Keep | Replace |
| `upload/page.tsx`, `case-conversation.tsx` | "This prototype can't read real files, and should never receive real medical information" (only under `prototype`, i.e. mock mode) | P | Keep (shows only in sample mode) | Disappears with real API mode |
| `profile/page.tsx` "Offline demo data", `second-opinion` "Prototype: files aren't read", `analysis` "Prototype: takes 20 s" | prototype controls | P | Keep | Hidden automatically in real mode |
| `evidence/page.tsx`, `section-renderer.tsx` | "synthetic placeholder summaries, not real guidelines" | C | Keep: the reference library is synthetic | Replace only when a real, licensed library exists |
| `app/robots.ts` | disallow all | M | Keep | Change at launch |
| Mock scenarios, `common.synthetic` tag | sample-case labels | P | Keep | n/a |

Removable now: nothing. Restrictions that must remain until the gates in `registry/release_gates.yaml` pass: all of
the above.
