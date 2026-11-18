/**
 * "22.7196, 75.8577" as copied from Google Maps (long-press a place, tap the numbers) into a latitude and a longitude.
 * Accepts a comma or whitespace between them. Anything out of range, or not two numbers, is null: a wrong pin would send
 * patients to the wrong place, so it is never guessed.
 */
export function parseLatLng(text: string): { lat: number; lng: number } | null {
  const parts = text.trim().split(/[\s,;]+/).filter(Boolean);
  if (parts.length !== 2) return null;
  const [lat, lng] = parts.map(Number) as [number, number];
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null;
  if (lat < -90 || lat > 90 || lng < -180 || lng > 180) return null;
  return { lat, lng };
}
