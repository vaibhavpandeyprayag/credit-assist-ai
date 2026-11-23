/** 2500000 -> "25,00,000" (Indian digit grouping). */
export function indianDigits(n: number): string {
  const [whole, frac] = Math.abs(n).toFixed(2).split(".");
  const head = whole.slice(0, -3);
  const tail = whole.slice(-3);
  const groups = head ? head.replace(/\B(?=(\d{2})+(?!\d))/g, ",") + "," : "";
  return (n < 0 ? "-" : "") + groups + tail + (frac !== "00" ? `.${frac}` : "");
}

export const pct = (v: unknown) => (typeof v === "number" ? `${Math.round(v * 100)}%` : "-");

/** 1500000 -> "₹15 L", 25000000 -> "₹2.5 Cr", 85000 -> "₹85,000". */
export function compactInr(n: number): string {
  const a = Math.abs(n);
  if (a >= 1e7) return `₹${+(n / 1e7).toFixed(2)} Cr`;
  if (a >= 1e5) return `₹${+(n / 1e5).toFixed(2)} L`;
  return `₹${indianDigits(n)}`;
}

/** 360 -> "30 years", 18 -> "18 months". */
export function tenure(months: number | null | undefined): string | null {
  if (typeof months !== "number" || months <= 0) return null;
  if (months % 12 === 0) return `${months / 12} year${months === 12 ? "" : "s"}`;
  return `${months} months`;
}

/** ISO time -> "20 Nov 2026". */
export function shortDate(iso: string | null | undefined): string {
  if (!iso) return "-";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "-" : d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

/** ISO time -> "20 Nov 2026, 1:15 pm". */
export function dateTime(iso: string | null | undefined): string {
  if (!iso) return "-";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? "-"
    : d.toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
}
