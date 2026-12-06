import { describe, expect, it } from "vitest";
import { sanitizeCsvCell } from "../src/utils/csv";
import {
  decimalToPercentInput,
  formatCompactCurrency,
  formatCurrency,
  formatDecimalPercent,
  formatINR,
  formatRatio,
  formatYears,
  percentInputToDecimal,
} from "../src/utils/format";

describe("Financial Formatting & Unit Conversion Utilities", () => {
  it("formats positive, zero, and negative INR values using en-IN grouping", () => {
    expect(formatINR(2500000, 0)).toBe("₹25,00,000");
    expect(formatINR(203582.15)).toBe("₹2,03,582.15");
    expect(formatINR(-697611.9)).toBe("-₹6,97,611.90");
    expect(formatINR(-0)).toBe("₹0.00");
    expect(formatINR(-1e-12)).toBe("₹0.00");
    expect(formatINR(null)).toBe("N/A");
    expect(formatINR(Number.NaN)).toBe("N/A");
    expect(formatINR(Number.POSITIVE_INFINITY)).toBe("N/A");
  });

  it("formats secondary currencies without converting numeric magnitudes", () => {
    expect(formatCurrency(2500000, "USD", 0)).toBe("$2,500,000");
    expect(formatCurrency(-1250.5, "GBP", 2)).toBe("-£1,250.50");
  });

  it("formats compact INR axis ticks in Lakhs and Crores", () => {
    expect(formatCompactCurrency(2500000, "INR")).toBe("₹25.00L");
    expect(formatCompactCurrency(12500000, "INR")).toBe("₹1.25Cr");
    expect(formatCompactCurrency(-697611.9, "INR")).toBe("-₹6.98L");
  });

  it("converts decimals to percentages and formats rates safely", () => {
    expect(formatDecimalPercent(0.15238237, 2)).toBe("15.24%");
    expect(formatDecimalPercent(0.15238237, 4)).toBe("15.2382%");
    expect(formatDecimalPercent(null)).toBe("N/A");
    expect(decimalToPercentInput(0.12)).toBe(12);
    expect(percentInputToDecimal(12)).toBe(0.12);
    expect(percentInputToDecimal(15.25)).toBeCloseTo(0.1525, 8);
  });

  it("formats Profitability Index ratios and Payback periods cleanly", () => {
    expect(formatRatio(1.08143286, 4)).toBe("1.0814");
    expect(formatRatio(null)).toBe("N/A");
    expect(formatYears(3.333333)).toBe("3.33 yrs (3y 4m)");
    expect(formatYears(null)).toBe("Not recovered");
  });

  it("neutralizes spreadsheet formula-injection prefixes in CSV exports", () => {
    expect(sanitizeCsvCell("=CMD()")).toBe("'=CMD()");
    expect(sanitizeCsvCell("+1+1")).toBe("'+1+1");
    expect(sanitizeCsvCell("@SUM(A1)")).toBe("'@SUM(A1)");
    expect(sanitizeCsvCell(203582.15)).toBe("203582.15");
    expect(sanitizeCsvCell("Pricing, Ops")).toBe('"Pricing, Ops"');
  });
});
