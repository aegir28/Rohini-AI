import { describe, expect, it } from "vitest";
import { clinicInstallLink } from "@/lib/links";
import { formatBits, qrModules, qrSvgPath, reedSolomonRemainder, versionBits } from "@/lib/qr";

/**
 * There is no QR scanner to point at the output here, so this proves the symbol three ways: published reference
 * values for each building block, structural rules from the standard, and a DECODER written separately from the
 * encoder (own field arithmetic, own function-module map, own tables) that reads the finished symbol back to the
 * original text with every Reed-Solomon check passing.
 */

describe("building blocks against published values", () => {
  it("Reed-Solomon: the standard's worked example (01234567, version 1-M)", () => {
    const data = [16, 32, 12, 86, 97, 128, 236, 17, 236, 17, 236, 17, 236, 17, 236, 17];
    expect(reedSolomonRemainder(data, 10)).toEqual([165, 36, 212, 193, 237, 54, 199, 135, 44, 85]);
  });

  it("Reed-Solomon: the widely used HELLO WORLD example (version 1-M)", () => {
    const data = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17];
    expect(reedSolomonRemainder(data, 10)).toEqual([196, 35, 39, 119, 235, 215, 231, 226, 93, 23]);
  });

  it("the format word for level M, all eight masks", () => {
    const expected = [
      "101010000010010", "101000100100101", "101111001111100", "101101101001011",
      "100010111111001", "100000011001110", "100111110010111", "100101010100000",
    ];
    for (let mask = 0; mask < 8; mask++) expect(formatBits(mask).toString(2).padStart(15, "0"), `mask ${mask}`).toBe(expected[mask]);
  });

  it("the version word", () => {
    expect(versionBits(7)).toBe(0b000111110010010100);
    expect(versionBits(8)).toBe(0b001000010110111100);
  });
});

// ── an independent decoder ──────────────────────────────────────────────────────────────────────
const EXP: number[] = [];
const LOG: number[] = new Array<number>(256).fill(0);
for (let i = 0, x = 1; i < 255; i++) {
  EXP[i] = x;
  LOG[x] = i;
  x <<= 1;
  if (x & 0x100) x ^= 0x11d;
}
const mul = (a: number, b: number) => (a === 0 || b === 0 ? 0 : EXP[(LOG[a]! + LOG[b]!) % 255]!);

const ALIGN: Record<number, number[]> = {
  1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50],
};
const BLOCKS: Record<number, [number, number]> = {
  1: [1, 10], 2: [1, 16], 3: [1, 26], 4: [2, 18], 5: [2, 24], 6: [4, 16], 7: [4, 18], 8: [4, 22], 9: [5, 22], 10: [5, 26],
};
const TOTAL: Record<number, number> = { 1: 26, 2: 44, 3: 70, 4: 100, 5: 134, 6: 172, 7: 196, 8: 242, 9: 292, 10: 346 };

function decode(m: boolean[][]): string {
  const n = m.length;
  const version = (n - 17) / 4;
  expect(Number.isInteger(version) && version >= 1 && version <= 10).toBe(true);

  // Function modules, from the standard's layout (not from the encoder).
  const fn = Array.from({ length: n }, () => new Array<boolean>(n).fill(false));
  const mark = (x0: number, y0: number, w: number, h: number) => {
    for (let y = y0; y < y0 + h; y++) for (let x = x0; x < x0 + w; x++) fn[y]![x] = true;
  };
  mark(0, 0, 9, 9);
  mark(n - 8, 0, 8, 9);
  mark(0, n - 8, 9, 8);
  for (let i = 0; i < n; i++) {
    fn[6]![i] = true;
    fn[i]![6] = true;
  }
  const al = ALIGN[version]!;
  for (const cy of al) {
    for (const cx of al) {
      const corner = (cx === 6 && cy === 6) || (cx === 6 && cy === al[al.length - 1]) || (cx === al[al.length - 1] && cy === 6);
      if (!corner) mark(cx - 2, cy - 2, 5, 5);
    }
  }
  if (version >= 7) {
    mark(n - 11, 0, 3, 6);
    mark(0, n - 11, 6, 3);
  }

  // Format word: both copies agree, BCH-valid, level M.
  const read = (cells: [number, number][]) => cells.reduce((acc, [x, y], i) => acc | ((m[y]![x] ? 1 : 0) << i), 0);
  const copy1 = read([[8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8], [7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8]]);
  const copy2 = read([
    ...Array.from({ length: 8 }, (_, i): [number, number] => [n - 1 - i, 8]),
    ...Array.from({ length: 7 }, (_, i): [number, number] => [8, n - 7 + i]),
  ]);
  expect(copy2).toBe(copy1);
  const word = copy1 ^ 0x5412;
  let rem = word >> 10;
  for (let i = 0; i < 10; i++) rem = (rem << 1) ^ ((rem >> 9) * 0x537);
  expect(rem & 0x3ff).toBe(word & 0x3ff);
  expect(word >> 13).toBe(0); // error correction level M
  const mask = (word >> 10) & 7;
  expect(m[n - 8]![8]).toBe(true); // the always-dark module

  const masked = (x: number, y: number) =>
    [(x + y) % 2 === 0, y % 2 === 0, x % 3 === 0, (x + y) % 3 === 0, (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0,
      ((x * y) % 2) + ((x * y) % 3) === 0, (((x * y) % 2) + ((x * y) % 3)) % 2 === 0, (((x + y) % 2) + ((x * y) % 3)) % 2 === 0][mask]!;

  const bits: number[] = [];
  let pair = 0; // the first pair of columns is read upward, then they alternate
  for (let right = n - 1; right >= 1; right -= 2, pair++) {
    if (right === 6) right = 5;
    const up = pair % 2 === 0;
    for (let v = 0; v < n; v++) {
      const y = up ? n - 1 - v : v;
      for (const x of [right, right - 1]) {
        if (fn[y]![x]) continue;
        bits.push((m[y]![x]! !== masked(x, y) ? 1 : 0));
      }
    }
  }
  const total = TOTAL[version]!;
  const words: number[] = [];
  for (let i = 0; i < total; i++) words.push(parseInt(bits.slice(i * 8, i * 8 + 8).join(""), 2));

  // De-interleave into blocks, check each block's Reed-Solomon syndromes, collect the data.
  const [numBlocks, eccLen] = BLOCKS[version]!;
  const shortBlocks = numBlocks - (total % numBlocks);
  const shortLen = Math.floor(total / numBlocks);
  const blocks: number[][] = Array.from({ length: numBlocks }, () => []);
  let k = 0;
  for (let col = 0; col < shortLen - eccLen + 1; col++) {
    for (let b = 0; b < numBlocks; b++) {
      if (col === shortLen - eccLen && b < shortBlocks) continue;
      blocks[b]!.push(words[k++]!);
    }
  }
  for (let col = 0; col < eccLen; col++) for (let b = 0; b < numBlocks; b++) blocks[b]!.push(words[k++]!);
  expect(k).toBe(total);
  const data: number[] = [];
  for (const block of blocks) {
    for (let i = 0; i < eccLen; i++) {
      // Evaluate the codeword polynomial at alpha^i; a valid block gives zero at every root.
      let acc = 0;
      for (const c of block) acc = mul(acc, EXP[i]!) ^ c;
      expect(acc, `RS syndrome ${i}`).toBe(0);
    }
    data.push(...block.slice(0, block.length - eccLen));
  }

  const stream = data.map((b) => b.toString(2).padStart(8, "0")).join("");
  expect(stream.slice(0, 4)).toBe("0100"); // byte mode
  const lenBits = version <= 9 ? 8 : 16;
  const length = parseInt(stream.slice(4, 4 + lenBits), 2);
  const out: number[] = [];
  for (let i = 0; i < length; i++) out.push(parseInt(stream.slice(4 + lenBits + i * 8, 12 + lenBits + i * 8), 2));
  return new TextDecoder().decode(new Uint8Array(out));
}

describe("the finished symbol", () => {
  const samples = [
    "A",
    "https://rohini.example/send/CLINICA1",
    "https://app.rohiniai.example.com/send/NARAYANABGLR?utm_source=reception_qr",
    clinicInstallLink("NARAYANABGLR"), // the real thing: the Google Play address the sign carries
    "x".repeat(84), // fills version 5
    "https://rohini.example/send/" + "Z".repeat(100), // version 7 or 8: version info + three alignment rows
    "ro".repeat(106) + "q", // 213 bytes: the largest this encoder takes (version 10)
    "आपका क्लीनिक: https://rohini.example/send/DEMO", // multi-byte text
  ];
  for (const text of samples) {
    it(`reads back to the original: ${text.slice(0, 28)}… (${new TextEncoder().encode(text).length} bytes)`, () => {
      expect(decode(qrModules(text))).toBe(text);
    });
  }

  it("has the three finder patterns, the timing lines, and nothing wider than a quiet-zoned square", () => {
    const m = qrModules("https://rohini.example/send/CLINICA1");
    const n = m.length;
    const finder = (x0: number, y0: number) => {
      for (let dy = 0; dy < 7; dy++) {
        for (let dx = 0; dx < 7; dx++) {
          const ring = Math.max(Math.abs(dx - 3), Math.abs(dy - 3));
          expect(m[y0 + dy]![x0 + dx], `${x0},${y0},${dx},${dy}`).toBe(ring !== 2);
        }
      }
    };
    finder(0, 0);
    finder(n - 7, 0);
    finder(0, n - 7);
    for (let i = 8; i < n - 8; i++) {
      expect(m[6]![i]).toBe(i % 2 === 0);
      expect(m[i]![6]).toBe(i % 2 === 0);
    }
  });

  it("is deterministic, and different links give different symbols", () => {
    expect(qrModules("https://a.example/send/ONE")).toEqual(qrModules("https://a.example/send/ONE"));
    expect(qrModules("https://a.example/send/ONE")).not.toEqual(qrModules("https://a.example/send/TWO"));
  });

  it("refuses text that does not fit instead of drawing a wrong symbol", () => {
    expect(() => qrModules("y".repeat(214))).toThrow(/too long/);
  });

  it("draws a path inside its own square, with the quiet zone", () => {
    const m = qrModules("https://rohini.example/send/CLINICA1");
    const { path, size } = qrSvgPath(m);
    expect(size).toBe(m.length + 8);
    expect(path.startsWith("M4 4")).toBe(true); // the first dark module is the finder's corner, 4 modules in
    const numbers = [...path.matchAll(/[Mhv]-?\d+(?: \d+)?/g)].length;
    expect(numbers).toBeGreaterThan(50);
  });
});
