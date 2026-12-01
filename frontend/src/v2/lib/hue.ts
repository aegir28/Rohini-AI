/** A stable avatar hue for an id or e-mail address (the same on every device). */
export const hueFor = (id: string): number => {
  let h = 0;
  for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) % 360;
  return h;
};
