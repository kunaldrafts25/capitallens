/**
 * Canonical INR and decimal-rate formatting utilities matching
 * documentation/architecture/API_AND_DOMAIN_CONTRACTS.md.
 */

export function formatINR(value: number, fractionDigits = 2): string {
  const formatter = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  });
  return formatter.format(value);
}

export function formatDecimalPercent(decimalValue: number | null, fractionDigits = 2): string {
  if (decimalValue === null || !Number.isFinite(decimalValue)) {
    return "N/A";
  }
  return `${(decimalValue * 100).toFixed(fractionDigits)}%`;
}
