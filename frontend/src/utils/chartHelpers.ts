export function getChartPalette(isDark: boolean) {
  return {
    grid: isDark ? "#1e293b" : "#e2e8f0",
    axis: isDark ? "#94a3b8" : "#64748b",
    tooltipBg: isDark ? "#0f172a" : "#ffffff",
    tooltipBorder: isDark ? "#334155" : "#cbd5e1",
    tooltipText: isDark ? "#f8fafc" : "#0f172a",
    navy: isDark ? "#60a5fa" : "#0b132b",
    teal: "#0f766e",
    emerald: "#10b981",
    amber: "#d97706",
    rose: "#e11d48",
    indigo: "#4f46e5",
    slate: isDark ? "#64748b" : "#94a3b8",
  };
}
