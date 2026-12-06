import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useTheme } from "../../context/ThemeContext";
import type { CurrencyCode, ValuationResult } from "../../types/domain";
import { getChartPalette } from "../../utils/chartHelpers";
import { formatCompactCurrency, formatCurrency } from "../../utils/format";
import { ChartResponsiveBox } from "./ChartCard";

export interface ProfileSeries {
  id: string;
  label: string;
  valuation: ValuationResult;
}

export function CompareNpvProfilesChart({
  series,
  currency,
  hurdleRate,
}: {
  series: ProfileSeries[];
  currency: CurrencyCode;
  hurdleRate?: number;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);
  const colors = [palette.teal, palette.navy, palette.amber, palette.indigo, palette.rose];

  // Align rate points across all series
  const rateSet = new Set<number>();
  series.forEach((s) => {
    s.valuation.npv_profile.forEach((pt) => {
      rateSet.add(Number((pt.rate * 100).toFixed(2)));
    });
  });
  const sortedRates = Array.from(rateSet).sort((a, b) => a - b);

  const data = sortedRates.map((ratePct) => {
    const row: Record<string, number | undefined> = { ratePct };
    series.forEach((s) => {
      const exact = s.valuation.npv_profile.find(
        (p) => Math.abs(p.rate * 100 - ratePct) < 0.05,
      );
      if (exact) {
        row[s.id] = exact.npv;
      }
    });
    return row;
  });

  return (
    <ChartResponsiveBox>
      <LineChart data={data} margin={{ top: 10, right: 18, left: 8, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} />
        <XAxis
          dataKey="ratePct"
          type="number"
          domain={["dataMin", "dataMax"]}
          tick={{ fill: palette.axis, fontSize: 11 }}
          tickFormatter={(v) => `${v}%`}
        />
        <YAxis
          tick={{ fill: palette.axis, fontSize: 11 }}
          tickFormatter={(v) => formatCompactCurrency(Number(v), currency)}
          width={76}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: palette.tooltipBg,
            borderColor: palette.tooltipBorder,
            color: palette.tooltipText,
            borderRadius: "8px",
            fontSize: "12px",
          }}
          labelFormatter={(l) => `Discount Rate: ${Number(l).toFixed(2)}%`}
          formatter={(val, name) => [
            formatCurrency(Number(val ?? 0), currency),
            String(name),
          ]}
        />
        <Legend wrapperStyle={{ fontSize: "12px" }} />
        <ReferenceLine y={0} stroke={palette.axis} />
        {hurdleRate !== undefined && (
          <ReferenceLine
            x={Number((hurdleRate * 100).toFixed(2))}
            stroke={palette.amber}
            strokeDasharray="4 4"
          />
        )}
        {series.map((s, idx) => (
          <Line
            key={s.id}
            type="monotone"
            dataKey={s.id}
            name={s.label}
            stroke={colors[idx % colors.length]}
            strokeWidth={2.2}
            dot={false}
            connectNulls
          />
        ))}
      </LineChart>
    </ChartResponsiveBox>
  );
}
