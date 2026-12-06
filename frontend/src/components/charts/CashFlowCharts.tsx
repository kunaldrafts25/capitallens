import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useTheme } from "../../context/ThemeContext";
import type { CashFlowPeriodRow, CurrencyCode } from "../../types/domain";
import { getChartPalette } from "../../utils/chartHelpers";
import { formatCompactCurrency, formatCurrency } from "../../utils/format";
import { ChartResponsiveBox } from "./ChartCard";

export function AnnualCashFlowBarChart({
  rows,
  currency,
}: {
  rows: CashFlowPeriodRow[];
  currency: CurrencyCode;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  return (
    <ChartResponsiveBox>
      <BarChart data={rows} margin={{ top: 10, right: 16, left: 6, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} vertical={false} />
        <XAxis dataKey="label" tick={{ fill: palette.axis, fontSize: 11 }} />
        <YAxis
          tick={{ fill: palette.axis, fontSize: 11 }}
          tickFormatter={(v) => formatCompactCurrency(Number(v), currency)}
          width={72}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: palette.tooltipBg,
            borderColor: palette.tooltipBorder,
            color: palette.tooltipText,
            borderRadius: "8px",
            fontSize: "12px",
          }}
          formatter={(val) => [formatCurrency(Number(val ?? 0), currency), "Net Cash Flow"]}
        />
        <ReferenceLine y={0} stroke={palette.axis} />
        <Bar dataKey="net_cash_flow" name="Net Cash Flow" radius={[4, 4, 0, 0]}>
          {rows.map((row) => (
            <Cell
              key={row.period}
              fill={row.net_cash_flow >= 0 ? palette.teal : palette.rose}
            />
          ))}
        </Bar>
      </BarChart>
    </ChartResponsiveBox>
  );
}

export function DiscountedCashFlowBarChart({
  rows,
  currency,
}: {
  rows: CashFlowPeriodRow[];
  currency: CurrencyCode;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  return (
    <ChartResponsiveBox>
      <BarChart data={rows} margin={{ top: 10, right: 16, left: 6, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} vertical={false} />
        <XAxis dataKey="label" tick={{ fill: palette.axis, fontSize: 11 }} />
        <YAxis
          tick={{ fill: palette.axis, fontSize: 11 }}
          tickFormatter={(v) => formatCompactCurrency(Number(v), currency)}
          width={72}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: palette.tooltipBg,
            borderColor: palette.tooltipBorder,
            color: palette.tooltipText,
            borderRadius: "8px",
            fontSize: "12px",
          }}
          formatter={(val, name) => [
            formatCurrency(Number(val ?? 0), currency),
            String(name),
          ]}
        />
        <Legend wrapperStyle={{ fontSize: "12px" }} />
        <ReferenceLine y={0} stroke={palette.axis} />
        <Bar
          dataKey="net_cash_flow"
          name="Nominal Net CF"
          fill={palette.slate}
          radius={[4, 4, 0, 0]}
        />
        <Bar
          dataKey="present_value"
          name="Discounted PV"
          fill={palette.emerald}
          radius={[4, 4, 0, 0]}
        />
      </BarChart>
    </ChartResponsiveBox>
  );
}

export function CumulativeCashFlowLineChart({
  rows,
  currency,
}: {
  rows: CashFlowPeriodRow[];
  currency: CurrencyCode;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  return (
    <ChartResponsiveBox>
      <LineChart data={rows} margin={{ top: 10, right: 16, left: 6, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} />
        <XAxis dataKey="label" tick={{ fill: palette.axis, fontSize: 11 }} />
        <YAxis
          tick={{ fill: palette.axis, fontSize: 11 }}
          tickFormatter={(v) => formatCompactCurrency(Number(v), currency)}
          width={72}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: palette.tooltipBg,
            borderColor: palette.tooltipBorder,
            color: palette.tooltipText,
            borderRadius: "8px",
            fontSize: "12px",
          }}
          formatter={(val, name) => [
            formatCurrency(Number(val ?? 0), currency),
            String(name),
          ]}
        />
        <Legend wrapperStyle={{ fontSize: "12px" }} />
        <ReferenceLine y={0} stroke={palette.amber} strokeDasharray="4 4" />
        <Line
          type="monotone"
          dataKey="cumulative_cash_flow"
          name="Cumulative Undiscounted CF"
          stroke={palette.navy}
          strokeWidth={2.2}
          dot={{ r: 3.5 }}
        />
        <Line
          type="monotone"
          dataKey="cumulative_present_value"
          name="Cumulative Discounted PV"
          stroke={palette.emerald}
          strokeWidth={2.2}
          dot={{ r: 3.5 }}
        />
      </LineChart>
    </ChartResponsiveBox>
  );
}
