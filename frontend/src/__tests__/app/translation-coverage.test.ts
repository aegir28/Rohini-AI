import { describe, expect, it } from "vitest";
import { APP } from "@/i18n/app-text";
import { CHAT } from "@/i18n/chat-text";
import { CREDITS } from "@/i18n/credits-text";
import { FAMILY } from "@/i18n/family-text";
import { PROFILE } from "@/i18n/profile-text";

/** Every screen's words exist in English and Hindi; Hindi is really Devanagari (a brand name such as "WhatsApp" may stay the same). */
const TABLES = { APP, CHAT, CREDITS, FAMILY, PROFILE } as Record<string, Record<string, { en: string; hi: string; hinglish?: string }>>;
const DEVANAGARI = /[ऀ-ॿ]/;
const LETTERS = /[A-Za-z]{3,}/;

describe("English and Hindi on every screen", () => {
  for (const [name, table] of Object.entries(TABLES)) {
    it(`${name}: every entry has English and Hindi text`, () => {
      const empty = Object.entries(table).filter(([, v]) => !v.en?.trim() || !v.hi?.trim()).map(([k]) => k);
      expect(empty).toEqual([]);
    });
    it(`${name}: Hindi is written in Devanagari wherever the English has words`, () => {
      const notHindi = Object.entries(table)
        .filter(([, v]) => LETTERS.test(v.en.replace(/\{[^}]*\}/g, "")) && !DEVANAGARI.test(v.hi) && v.hi !== v.en)
        .map(([k]) => k);
      expect(notHindi).toEqual([]);
    });
  }
});
