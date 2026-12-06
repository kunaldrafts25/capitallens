import {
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
import type { CurrencyCode, ScenarioItemResult } from "../../types/domain";
import { getChartPalette } from "../../utils/chartHelpers";
import { formatCompactCurrency, formatCurrency, formatDecimalPercent } from "../../utils/format";
import { ChartResponsiveBox } from "./ChartCard";

export function ScenarioNpvChart({
  scenarios,
  currency,
}: {
  scenarios: ScenarioItemResult[];
  currency: CurrencyCode;
}) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  const data = scenarios.map((s) => ({
    name: s.name,
    npv: s.valuation.npv,
    irrPct: s.valuation.irr !== null ? Number((s.valuation.irr * 100).toFixed(2)) : null,
  }));

  return (
    <ChartResponsiveBox>
      <BarChart data={data} margin={{ top: 10, right: 16, left: 6, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} vertical={false} />
        <XAxis dataKey="name" tick={{ fill: palette.axis, fontSize: 11 }} />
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
          formatter={(val) => [formatCurrency(Number(val ?? 0), currency), "Scenario NPV"]}
        />
        <ReferenceLine y={0} stroke={palette.axis} />
        <Bar dataKey="npv" name="NPV" radius={[4, 4, 0, 0]}>
          {data.map((entry) => (
            <Cell
              key={entry.name}
              fill={entry.npv >= 0 ? palette.emerald : palette.rose}
            />
          ))}
        </Bar>
      </BarChart>
    </ChartResponsiveBox>
  );
}

export function ScenarioIrrChart({ scenarios }: { scenarios: ScenarioItemResult[] }) {
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);

  const data = scenarios.map((s) => ({
    name: s.name,
    irrPct: s.valuation.irr !== null ? Number((s.valuation.irr * 100).toFixed(2)) : 0,
    hasIrr: s.valuation.irr !== null,
    irrRaw: s.valuation.irr,
  }));

  return (
    <ChartResponsiveBox>
      <BarChart data={data} margin={{ top: 10, right: 16, left: 6, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} vertical={false} />
        <XAxis dataKey="name" tick={{ fill: palette.axis, fontSize: 11 }} />
        <YAxis
          tick={{ fill: palette.axis, fontSize: 11 }}
          tickFormatter={(v) => `${v}%`}
          width={56}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: palette.tooltipBg,
            borderColor: palette.tooltipBorder,
            color: palette.tooltipText,
            borderRadius: "8px",
            fontSize: "12px",
          }}
          formatter={(_val, _name, props) => {
            const raw = props?.payload?.irrRaw as number | null | undefined;
            return [formatDecimalPercent(raw ?? null, 2), "Scenario IRR"];
          }}
        />
        <ReferenceLine y={0} stroke={palette.axis} />
        <Bar dataKey="irrPct" name="IRR (%)" fill={palette.teal} radius={[4, 4, 0, 0]} />
      </BarChart>
    </ChartResponsiveBox>
  );
}
