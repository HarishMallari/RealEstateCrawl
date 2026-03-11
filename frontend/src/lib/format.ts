import numeral from "numeral";

/**
 * Format Indian Rupee values (Lac / Cr notation).
 */
export function formatPrice(value: number | null | undefined): string {
  if (!value) return "—";
  if (value >= 1_00_00_000) {
    return `₹${(value / 1_00_00_000).toFixed(2)} Cr`;
  }
  if (value >= 1_00_000) {
    return `₹${(value / 1_00_000).toFixed(2)} Lac`;
  }
  return `₹${numeral(value).format("0,0")}`;
}

/**
 * Format price per sqft.
 */
export function formatPricePerSqft(value: number | null | undefined): string {
  if (!value) return "—";
  return `₹${numeral(value).format("0,0")}/sqft`;
}

/**
 * Format area in sqft.
 */
export function formatArea(value: number | null | undefined): string {
  if (!value) return "—";
  return `${numeral(value).format("0,0")} sqft`;
}

/**
 * Format percentage change with arrow.
 */
export function formatChange(value: number | null | undefined): {
  text: string;
  isPositive: boolean;
} {
  if (value === null || value === undefined)
    return { text: "—", isPositive: true };
  const sign = value >= 0 ? "+" : "";
  return {
    text: `${sign}${value.toFixed(1)}%`,
    isPositive: value >= 0,
  };
}

/**
 * Format large numbers concisely.
 */
export function formatNumber(value: number | null | undefined): string {
  if (!value) return "0";
  return numeral(value).format("0,0");
}

/**
 * Score color based on 0-100 value.
 */
export function scoreColor(score: number): string {
  if (score >= 80) return "text-emerald-400";
  if (score >= 60) return "text-blue-400";
  if (score >= 40) return "text-yellow-400";
  return "text-red-400";
}

/**
 * Score background gradient color.
 */
export function scoreBgColor(score: number): string {
  if (score >= 80) return "from-emerald-500/20 to-emerald-500/5";
  if (score >= 60) return "from-blue-500/20 to-blue-500/5";
  if (score >= 40) return "from-yellow-500/20 to-yellow-500/5";
  return "from-red-500/20 to-red-500/5";
}

/**
 * Platform display name.
 */
export function platformName(slug: string): string {
  const names: Record<string, string> = {
    ninetynine_acres: "99acres",
    housing: "Housing.com",
    nobroker: "NoBroker",
    magicbricks: "MagicBricks",
    commonfloor: "CommonFloor",
    squareyards: "Square Yards",
    proptiger: "PropTiger",
    roofandfloor: "RoofandFloor",
    sulekha: "Sulekha",
    quikr: "Quikr",
    makaan: "Makaan",
    nestaway: "Nestaway",
    rera_karnataka: "RERA Karnataka",
  };
  return names[slug] || slug.replace(/_/g, " ");
}

/**
 * Zone display colors.
 */
export function zoneColor(zone: string): string {
  const colors: Record<string, string> = {
    north: "bg-sky-500",
    south: "bg-emerald-500",
    east: "bg-amber-500",
    west: "bg-purple-500",
    central: "bg-rose-500",
  };
  return colors[zone?.toLowerCase()] || "bg-slate-500";
}
