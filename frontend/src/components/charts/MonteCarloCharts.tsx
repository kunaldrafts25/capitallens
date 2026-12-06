import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useTheme } from "../../context/ThemeContext";
import type { CurrencyCode, MonteCarloResponse } from "../../types/domain";
import { getChartPalette } from "../../utils/chartHelpers";
import { formatCompactCurrency, formatCurrency, formatDecimalPercent } from "../../utils/format";
import { ChartResponsiveBox } from "./ChartCard";

export function MonteCarloHistogramChart({
  mc,
  currency,
}: {
  mc: MonteCarloResponse;
  currency: CurrencyCode;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  const data = mc.histogram.map((bin) => ({
    midpoint: (bin.bin_start + bin.bin_end) / 2,
    rangeLabel: `${formatCompactCurrency(bin.bin_start, currency)} to ${formatCompactCurrency(bin.bin_end, currency)}`,
    count: bin.count,
    isPositive: (bin.bin_start + bin.bin_end) / 2 >= 0,
  }));

  return (
    <ChartResponsiveBox>
      <BarChart data={data} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} vertical={false} />
        <XAxis
          dataKey="midpoint"
          tick={{ fill: palette.axis, fontSize: 10 }}
          tickFormatter={(v) => formatCompactCurrency(Number(v), currency)}
          minTickGap={24}
        />
        <YAxis tick={{ fill: palette.axis, fontSize: 11 }} width={48} />
        <Tooltip
          contentStyle={{
            backgroundColor: palette.tooltipBg,
            borderColor: palette.tooltipBorder,
            color: palette.tooltipText,
            borderRadius: "8px",
            fontSize: "12px",
          }}
          labelFormatter={(_l, payload) =>
            String(payload?.[0]?.payload?.rangeLabel ?? "")
          }
          formatter={(val) => [Number(val ?? 0), "Simulation Runs"]}
        />
        <Bar dataKey="count" name="Simulations" radius={[2, 2, 0, 0]}>
          {data.map((entry, idx) => (
            <Cell
              key={idx}
              fill={entry.isPositive ? palette.teal : palette.rose}
            />
          ))}
        </Bar>
      </BarChart>
    </ChartResponsiveBox>
  );
}

export function MonteCarloCdfChart({
  mc,
  currency,
}: {
  mc: MonteCarloResponse;
  currency: CurrencyCode;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  const data = mc.cdf_curve.map((pt) => ({
    value: pt.value,
    probPct: Number((pt.cumulative_prob * 100).toFixed(2)),
    probRaw: pt.cumulative_prob,
  }));

  return (
    <ChartResponsiveBox>
      <AreaChart data={data} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} />
        <XAxis
          dataKey="value"
          type="number"
          domain={["dataMin", "dataMax"]}
          tick={{ fill: palette.axis, fontSize: 10 }}
          tickFormatter={(v) => formatCompactCurrency(Number(v), currency)}
        />
        <YAxis
          tick={{ fill: palette.axis, fontSize: 11 }}
          domain={[0, 100]}
          tickFormatter={(v) => `${v}%`}
          width={48}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: palette.tooltipBg,
            borderColor: palette.tooltipBorder,
            color: palette.tooltipText,
            borderRadius: "8px",
            fontSize: "12px",
          }}
          labelFormatter={(v) => `NPV: ${formatCurrency(Number(v), currency)}`}
          formatter={(_val, _name, props) => [
            formatDecimalPercent(props?.payload?.probRaw ?? 0, 1),
            "Cumulative Probability",
          ]}
        />
        <ReferenceLine x={0} stroke={palette.rose} strokeDasharray="4 4" />
        <ReferenceLine y={50} stroke={palette.axis} strokeDasharray="3 3" />
        <Area
          type="monotone"
          dataKey="probPct"
          stroke={palette.indigo}
          fill={palette.indigo}
          fillOpacity={0.14}
          strokeWidth={2}
        />
      </AreaChart>
    </ChartResponsiveBox>
  );
}
