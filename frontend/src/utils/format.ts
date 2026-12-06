import type { CurrencyCode } from "../types/domain";

const CURRENCY_LOCALES: Record<CurrencyCode, string> = {
  INR: "en-IN",
  USD: "en-US",
  EUR: "en-IE",
  GBP: "en-GB",
};

const CURRENCY_SYMBOLS: Record<CurrencyCode, string> = {
  INR: "₹",
  USD: "$",
  EUR: "€",
  GBP: "£",
};

export function getCurrencySymbol(currency: CurrencyCode = "INR"): string {
  return CURRENCY_SYMBOLS[currency] ?? "₹";
}

function normalizeZero(value: number): number {
  return Math.abs(value) < 1e-9 ? 0 : value;
}

/**
 * Formats monetary figures strictly following en-IN grouping for INR
 * (e.g., ₹25,00,000, ₹2,03,582.15, -₹6,97,611.90).
 * Never scales or converts numeric values between currencies.
 */
export function formatCurrency(
  value: number | null | undefined,
  currency: CurrencyCode = "INR",
  fractionDigits = 2,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "N/A";
  }
  const normalized = normalizeZero(value);
  const locale = CURRENCY_LOCALES[currency] ?? "en-IN";
  const absFormatted = new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  }).format(Math.abs(normalized));

  return normalized < 0 ? `-${absFormatted}` : absFormatted;
}

export function formatINR(value: number | null | undefined, fractionDigits = 2): string {
  return formatCurrency(value, "INR", fractionDigits);
}

/**
 * Compact axis-friendly currency formatting using Indian Lakh/Crore notation for INR.
 */
export function formatCompactCurrency(
  value: number | null | undefined,
  currency: CurrencyCode = "INR",
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "N/A";
  }
  const normalized = normalizeZero(value);
  const sign = normalized < 0 ? "-" : "";
  const abs = Math.abs(normalized);
  const symbol = getCurrencySymbol(currency);

  if (currency === "INR") {
    if (abs >= 1e7) {
      return `${sign}${symbol}${(abs / 1e7).toFixed(2)}Cr`;
    }
    if (abs >= 1e5) {
      return `${sign}${symbol}${(abs / 1e5).toFixed(2)}L`;
    }
    if (abs >= 1e3) {
      return `${sign}${symbol}${(abs / 1e3).toFixed(1)}K`;
    }
    return `${sign}${symbol}${abs.toFixed(0)}`;
  }

  if (abs >= 1e6) {
    return `${sign}${symbol}${(abs / 1e6).toFixed(2)}M`;
  }
  if (abs >= 1e3) {
    return `${sign}${symbol}${(abs / 1e3).toFixed(1)}K`;
  }
  return `${sign}${symbol}${abs.toFixed(0)}`;
}

/**
 * Formats a wire decimal (e.g., 0.15238237) as a UI percentage string (e.g., "15.24%").
 */
export function formatDecimalPercent(
  decimalValue: number | null | undefined,
  fractionDigits = 2,
): string {
  if (decimalValue === null || decimalValue === undefined || !Number.isFinite(decimalValue)) {
    return "N/A";
  }
  const pct = normalizeZero(decimalValue * 100);
  return `${pct.toFixed(fractionDigits)}%`;
}

/**
 * Converts a wire decimal (0.12) into a numeric UI percentage input value (12).
 */
export function decimalToPercentInput(
  decimalValue: number | null | undefined,
  precision = 4,
): number {
  if (decimalValue === null || decimalValue === undefined || !Number.isFinite(decimalValue)) {
    return 0;
  }
  return Number((decimalValue * 100).toFixed(precision));
}

/**
 * Converts a UI percentage input value (12) into a wire decimal (0.12).
 */
export function percentInputToDecimal(percentValue: number): number {
  if (!Number.isFinite(percentValue)) {
    return 0;
  }
  return percentValue / 100;
}

export function formatRatio(
  value: number | null | undefined,
  fractionDigits = 4,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "N/A";
  }
  return normalizeZero(value).toFixed(fractionDigits);
}

export function formatYears(years: number | null | undefined): string {
  if (years === null || years === undefined || !Number.isFinite(years)) {
    return "Not recovered";
  }
  const wholeYears = Math.floor(years);
  const months = Math.round((years - wholeYears) * 12);
  const adjustedYears = months === 12 ? wholeYears + 1 : wholeYears;
  const adjustedMonths = months === 12 ? 0 : months;
  return `${years.toFixed(2)} yrs (${adjustedYears}y ${adjustedMonths}m)`;
}

export function formatNumber(
  value: number | null | undefined,
  fractionDigits = 2,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "N/A";
  }
  return new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  }).format(normalizeZero(value));
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString("en-IN", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}
