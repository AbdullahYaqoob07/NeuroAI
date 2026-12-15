/** Display helpers shared by admin server and client components. */

const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const usdCompact = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  notation: "compact",
  maximumFractionDigits: 1,
});
const dateFormat = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  timeZone: "UTC",
});
const monthFormat = new Intl.DateTimeFormat("en-US", { month: "short", timeZone: "UTC" });

export const money = (cents: number | null | undefined) =>
  cents == null ? "—" : usd.format(cents / 100);

export const moneyCompact = (cents: number) => usdCompact.format(cents / 100);

export const date = (iso: string | null | undefined) =>
  iso ? dateFormat.format(new Date(iso)) : "—";

/** "2026-07" -> "Jul" */
export const monthLabel = (yearMonth: string) => monthFormat.format(new Date(`${yearMonth}-01T00:00:00Z`));

export const minutes = (seconds: number | null | undefined) =>
  seconds ? `${Math.round(seconds / 60)} min` : "—";

/** "partially_refunded" -> "Partially refunded" */
export const humanize = (value: string | null | undefined) =>
  value ? value.charAt(0).toUpperCase() + value.slice(1).replaceAll("_", " ") : "—";

export const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");

/** Strip tags from sanitized rich text for plain previews and form defaults. */
export const plainText = (html: string | null | undefined) =>
  (html ?? "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
