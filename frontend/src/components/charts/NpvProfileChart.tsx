import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceDot,
  ReferenceLine,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useTheme } from "../../context/ThemeContext";
import type { CurrencyCode, NpvProfilePoint } from "../../types/domain";
import { getChartPalette } from "../../utils/chartHelpers";
import { formatCompactCurrency, formatCurrency, formatDecimalPercent } from "../../utils/format";
import { ChartResponsiveBox } from "./ChartCard";

export function NpvProfileChart({
  profile,
  hurdleRate,
  irrRoots = [],
  currency,
}: {
  profile: NpvProfilePoint[];
  hurdleRate: number;
  irrRoots?: number[];
  currency: CurrencyCode;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  const chartData = profile.map((pt) => ({
    ratePct: Number((pt.rate * 100).toFixed(2)),
    rate: pt.rate,
    npv: pt.npv,
  }));

  const hurdlePct = Number((hurdleRate * 100).toFixed(2));
  const minRatePct = chartData[0]?.ratePct ?? 0;
  const maxRatePct = chartData[chartData.length - 1]?.ratePct ?? 50;

  return (
    <ChartResponsiveBox>
      <LineChart data={chartData} margin={{ top: 12, right: 20, left: 8, bottom: 4 }}>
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
          labelFormatter={(label) => `Discount Rate: ${Number(label).toFixed(2)}%`}
          formatter={(val) => [formatCurrency(Number(val ?? 0), currency), "NPV"]}
        />
        <ReferenceLine y={0} stroke={palette.axis} strokeWidth={1.2} />
        {hurdlePct >= minRatePct && hurdlePct <= maxRatePct && (
          <ReferenceLine
            x={hurdlePct}
            stroke={palette.amber}
            strokeDasharray="4 4"
            label={{
              value: `Hurdle ${formatDecimalPercent(hurdleRate, 1)}`,
              fill: palette.amber,
              fontSize: 11,
              position: "top",
            }}
          />
        )}
        <Line
          type="monotone"
          dataKey="npv"
          name="NPV"
          stroke={palette.teal}
          strokeWidth={2.5}
          dot={false}
          activeDot={{ r: 4 }}
        />
        {irrRoots
          .map((r) => Number((r * 100).toFixed(2)))
          .filter((rPct) => rPct >= minRatePct && rPct <= maxRatePct)
          .map((rPct, idx) => (
            <ReferenceDot
              key={`${rPct}-${idx}`}
              x={rPct}
              y={0}
              r={5}
              fill={palette.emerald}
              stroke="#ffffff"
              strokeWidth={1.5}
            />
          ))}
      </LineChart>
    </ChartResponsiveBox>
  );
}
