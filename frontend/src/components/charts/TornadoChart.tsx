import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ReferenceLine,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useTheme } from "../../context/ThemeContext";
import type { CurrencyCode, TornadoItem } from "../../types/domain";
import { getChartPalette } from "../../utils/chartHelpers";
import { formatCompactCurrency, formatCurrency } from "../../utils/format";
import { ChartResponsiveBox } from "./ChartCard";

export function TornadoChart({
  items,
  currency,
}: {
  items: TornadoItem[];
  currency: CurrencyCode;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  const baseNpv = items[0]?.base_npv ?? 0;
  const chartData = items.map((item) => ({
    label: item.variable_label,
    lowDelta: item.low_npv - item.base_npv,
    highDelta: item.high_npv - item.base_npv,
    lowNpv: item.low_npv,
    highNpv: item.high_npv,
  }));

  return (
    <ChartResponsiveBox>
      <BarChart
        data={chartData}
        layout="vertical"
        margin={{ top: 10, right: 24, left: 24, bottom: 4 }}
      >
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} horizontal={false} />
        <XAxis
          type="number"
          tick={{ fill: palette.axis, fontSize: 11 }}
          tickFormatter={(v) => formatCompactCurrency(Number(v) + baseNpv, currency)}
        />
        <YAxis
          type="category"
          dataKey="label"
          tick={{ fill: palette.axis, fontSize: 11 }}
          width={145}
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
            formatCurrency(Number(val ?? 0) + baseNpv, currency),
            `${String(name)} (Δ ${formatCurrency(Number(val ?? 0), currency)})`,
          ]}
        />
        <Legend wrapperStyle={{ fontSize: "12px" }} />
        <ReferenceLine x={0} stroke={palette.navy} strokeWidth={1.5} />
        <Bar
          dataKey="lowDelta"
          name="Low Input (-%)"
          fill={palette.rose}
          radius={[3, 3, 3, 3]}
        />
        <Bar
          dataKey="highDelta"
          name="High Input (+%)"
          fill={palette.emerald}
          radius={[3, 3, 3, 3]}
        />
      </BarChart>
    </ChartResponsiveBox>
  );
}
