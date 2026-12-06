import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "../src/App";
import { formatDecimalPercent, formatINR } from "../src/utils/formatters";

describe("CapitalLens Phase 1 Scaffold", () => {
  it("renders CapitalLens title and hypothetical label", () => {
    render(<App />);
    expect(screen.getByRole("heading", { name: "CapitalLens" })).toBeInTheDocument();
    expect(screen.getByText(/Hypothetical Financial Services Case Study/i)).toBeInTheDocument();
  });

  it("formats INR values and decimal rates per contract", () => {
    expect(formatINR(203582.15)).toBe("₹2,03,582.15");
    expect(formatDecimalPercent(0.15238237, 2)).toBe("15.24%");
    expect(formatDecimalPercent(null)).toBe("N/A");
  });
});
