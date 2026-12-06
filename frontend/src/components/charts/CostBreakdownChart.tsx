import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useTheme } from "../../context/ThemeContext";
import type { CurrencyCode, ProjectAssumptions } from "../../types/domain";
import { getChartPalette } from "../../utils/chartHelpers";
import { formatCompactCurrency, formatCurrency } from "../../utils/format";
import { ChartResponsiveBox } from "./ChartCard";

export function CostBreakdownChart({
  assumptions,
  currency,
}: {
  assumptions: ProjectAssumptions;
  currency: CurrencyCode;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  const breakdown = [
    { name: "Software Licenses", value: assumptions.software_license_cost },
    { name: "Infrastructure", value: assumptions.infrastructure_cost },
    { name: "Implementation", value: assumptions.implementation_cost },
    { name: "Training", value: assumptions.training_cost },
  ].filter((item) => item.value > 0);

  const data =
    breakdown.length > 0
      ? breakdown
      : [{ name: "Initial CapEx Outlay", value: assumptions.initial_outlay }];

  const colors = [palette.navy, palette.teal, palette.emerald, palette.indigo];

  return (
    <ChartResponsiveBox>
      <BarChart
        data={data}
        layout="vertical"
        margin={{ top: 8, right: 20, left: 20, bottom: 4 }}
      >
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} horizontal={false} />
        <XAxis
          type="number"
          tick={{ fill: palette.axis, fontSize: 11 }}
          tickFormatter={(v) => formatCompactCurrency(Number(v), currency)}
        />
        <YAxis
          type="category"
          dataKey="name"
          tick={{ fill: palette.axis, fontSize: 11 }}
          width={120}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: palette.tooltipBg,
            borderColor: palette.tooltipBorder,
            color: palette.tooltipText,
            borderRadius: "8px",
            fontSize: "12px",
          }}
          formatter={(val) => [formatCurrency(Number(val ?? 0), currency), "Year 0 Cost"]}
        />
        <Bar dataKey="value" radius={[0, 4, 4, 0]}>
          {data.map((_, idx) => (
            <Cell key={idx} fill={colors[idx % colors.length]} />
          ))}
        </Bar>
      </BarChart>
    </ChartResponsiveBox>
  );
}
