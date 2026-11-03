import { describe, expect, it } from "vitest";
import { en } from "./en";
import { hi } from "./hi";
import { setLocale, t, tr } from "./index";

const DEVANAGARI = /[ऀ-ॿ]/;
const LETTERS = /[A-Za-z]{3,}/;
const vars = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

describe("the Hindi catalogue", () => {
  it("has a Hindi text for every English key, and no key English does not have", () => {
    const enKeys = Object.keys(en).sort();
    const hiKeys = Object.keys(hi).sort();
    expect(enKeys.filter((k) => !(k in hi))).toEqual([]);
    expect(hiKeys.filter((k) => !(k in en))).toEqual([]);
  });

  it("has no empty Hindi text", () => {
    const empty = Object.entries(hi).filter(([, v]) => !v.trim()).map(([k]) => k);
    expect(empty).toEqual([]);
  });

  it("is written in Devanagari wherever the English has words", () => {
    const notHindi = (Object.keys(en) as (keyof typeof en)[]).filter((k) => {
      const english = en[k].replace(/\{[^}]*\}/g, "");
      return LETTERS.test(english) && !DEVANAGARI.test(hi[k]) && hi[k] !== en[k];
    });
    expect(notHindi).toEqual([]);
  });

  it("keeps every {placeholder} of the English text, no more and no fewer", () => {
    const wrong = (Object.keys(en) as (keyof typeof en)[]).filter((k) => vars(en[k]).join() !== vars(hi[k]).join());
    expect(wrong).toEqual([]);
  });

  it("t() speaks Hindi after setLocale('hi') and English again after setLocale('en')", () => {
    setLocale("hi");
    expect(t("nav.home")).toBe(hi["nav.home"]);
    expect(t("evidence.pageLabel", { page: 2 })).toContain("2");
    expect(tr(en["authmsg.wrong"])).toBe(hi["authmsg.wrong"]);
    expect(tr("a sentence nobody translated")).toBe("a sentence nobody translated");
    setLocale("en");
    expect(t("nav.home")).toBe(en["nav.home"]);
    expect(tr(en["authmsg.wrong"])).toBe(en["authmsg.wrong"]);
  });
});
