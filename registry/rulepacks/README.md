# Rule packs

Specialty knowledge for the case engine (`backend/app/casemodel`) lives here, one YAML file per situation, so a
specialty can be added or corrected without touching code. A pack says which expected follow-ups to look for (rule R10),
what usual practice is for this situation (shown to the patient only as QUESTIONS, never as a verdict), which kind of
specialist to see, what to bring, and which symptoms are red flags.

**Every pack here is engineer-drafted and `clinically_reviewed: false`.** The report says so next to anything taken from
a pack. A pack must not be marked reviewed until a named clinician has signed it off (add `reviewed_by` and
`reviewed_on`); the engine refuses to mark a pack reviewed without both.

Fields: `id`, `title`, `clinically_reviewed`, `match` (`any_text` keywords matched against conditions, symptoms and
procedures), `specialists`, `followups` (R10), `usual_practice`, `bring`, `red_flags`.
