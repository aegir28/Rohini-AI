/** Rupees from paise for display: "225", "800", "49.50" (no decimals when the amount is whole). */
export function rupees(paise: number): string {
  const whole = paise % 100 === 0;
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: 2 });
}
