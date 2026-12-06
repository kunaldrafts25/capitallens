import { AlertCircle, BookOpen, Moon, RotateCcw, Sun } from "lucide-react";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/Card";
import { TextInput } from "../components/ui/Input";
import { SelectField } from "../components/ui/Select";
import { useSettings } from "../context/SettingsContext";
import { useTheme } from "../context/ThemeContext";
import type { CurrencyCode } from "../types/domain";
import { decimalToPercentInput, percentInputToDecimal } from "../utils/format";

export function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const { settings, updateSettings, updateDecisionDefaults, resetSettings } =
    useSettings();

  return (
    <div className="space-y-5">
      <HypotheticalNotice />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Settings &amp; Methodology
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Configure display theme, INR numbering &amp; precision preferences, governance risk defaults, and review financial modeling formulas.
          </p>
        </div>

        <Button variant="outline" size="sm" onClick={resetSettings}>
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Reset Defaults
        </Button>
      </div>

      {/* Theme & Formatting */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Appearance &amp; Theme</CardTitle>
              <CardDescription>
                Persisted automatically in browser storage across sessions
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Button
              variant={theme === "light" ? "primary" : "outline"}
              onClick={() => setTheme("light")}
            >
              <Sun className="h-4 w-4" aria-hidden="true" />
              Light Enterprise Mode
            </Button>
            <Button
              variant={theme === "dark" ? "primary" : "outline"}
              onClick={() => setTheme("dark")}
            >
              <Moon className="h-4 w-4" aria-hidden="true" />
              Dark Navy Mode
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Currency &amp; Number Formatting</CardTitle>
              <CardDescription>
                Indian numbering (en-IN) lakh/crore grouping for INR
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <SelectField
                label="Display Currency Symbol"
                value={settings.displayCurrencyOverride}
                onChange={(e) =>
                  updateSettings({
                    displayCurrencyOverride: e.target.value as CurrencyCode | "PROJECT",
                  })
                }
                options={[
                  { value: "PROJECT", label: "Match Project (INR default)" },
                  { value: "INR", label: "INR (₹)" },
                  { value: "USD", label: "USD ($)" },
                  { value: "EUR", label: "EUR (€)" },
                  { value: "GBP", label: "GBP (£)" },
                ]}
              />
              <SelectField
                label="Currency Decimals"
                value={String(settings.currencyFractionDigits)}
                onChange={(e) =>
                  updateSettings({
                    currencyFractionDigits: Number(e.target.value) as 0 | 2,
                  })
                }
                options={[
                  { value: "2", label: "2 decimals (₹2,03,582.15)" },
                  { value: "0", label: "Whole units (₹25,00,000)" },
                ]}
              />
              <SelectField
                label="Rate Precision"
                value={String(settings.rateFractionDigits)}
                onChange={(e) =>
                  updateSettings({
                    rateFractionDigits: Number(e.target.value) as 2 | 4,
                  })
                }
                options={[
                  { value: "2", label: "2 decimals (15.24%)" },
                  { value: "4", label: "4 decimals (15.2382%)" },
                ]}
              />
            </div>

            <div
              role="note"
              className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/80 p-3 text-xs text-amber-950 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
              <span>
                <strong>FX Non-Conversion Notice:</strong> Changing the display currency symbol formats existing monetary figures using that currency symbol &amp; locale ONLY — it does <strong>not</strong> silently convert numeric magnitudes using foreign exchange rates.
              </span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Default Risk Tolerances */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Default Decision Engine Risk Tolerances</CardTitle>
            <CardDescription>
              Pre-populates governance criteria in the Executive Decision Report
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <TextInput
            type="number"
            step="0.5"
            label="Default Max Payback (Years)"
            value={settings.defaultDecisionPreferences.max_payback_years}
            onChange={(e) =>
              updateDecisionDefaults({
                max_payback_years: Number(e.target.value) || 4,
              })
            }
          />
          <TextInput
            type="number"
            step="1"
            label="Default Max P(NPV < 0) (%)"
            suffix="%"
            value={decimalToPercentInput(
              settings.defaultDecisionPreferences.max_negative_npv_prob,
              1,
            )}
            onChange={(e) =>
              updateDecisionDefaults({
                max_negative_npv_prob: percentInputToDecimal(Number(e.target.value) || 25),
              })
            }
          />
          <TextInput
            type="number"
            step="1000"
            label="Break-Even NPV Band (±INR)"
            value={settings.defaultDecisionPreferences.npv_breakeven_tolerance}
            onChange={(e) =>
              updateDecisionDefaults({
                npv_breakeven_tolerance: Number(e.target.value) || 10000,
              })
            }
          />
          <TextInput
            type="number"
            step="0.05"
            label="Default Minimum PI"
            value={settings.defaultDecisionPreferences.min_pi}
            onChange={(e) =>
              updateDecisionDefaults({
                min_pi: Number(e.target.value) || 1.0,
              })
            }
          />
        </CardContent>
      </Card>

      {/* Methodology & Formulas */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
            <div>
              <CardTitle>Documented Financial Formulas &amp; Conventions</CardTitle>
              <CardDescription>
                Authoritative domain contracts implemented across Python backend, Excel model, and React UI
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 text-xs leading-relaxed text-slate-600 md:grid-cols-2 dark:text-slate-300">
          <div className="rounded-lg bg-slate-50 p-3.5 dark:bg-slate-900">
            <h3 className="font-semibold text-slate-900 dark:text-white">
              1. Decimal Rate Wire Standard
            </h3>
            <p className="mt-1">
              All discount rates, WACC, IRR, MIRR, tax rates, and ROI are stored and transmitted over REST APIs as decimals (e.g., <code className="font-mono">0.12</code> = 12%). UI percentage fields explicitly convert by dividing/multiplying by 100.
            </p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3.5 dark:bg-slate-900">
            <h3 className="font-semibold text-slate-900 dark:text-white">
              2. Multi-Root &amp; Non-Conventional IRR Safety
            </h3>
            <p className="mt-1">
              IRR is solved via polynomial root finding plus dense bracket root refinement over (-100%, +∞). When multiple real roots exist (Descartes&apos; rule on multiple sign changes), <code className="font-mono">irr</code> is nullified, all roots are reported, and NPV/MIRR governs.
            </p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3.5 dark:bg-slate-900">
            <h3 className="font-semibold text-slate-900 dark:text-white">
              3. Mode B Unlevered Free Cash Flow
            </h3>
            <p className="mt-1">
              Unlevered FCF = NOPAT + Depreciation − CapEx − ΔNWC + After-Tax Terminal Value. Interest expense is excluded because financing costs are embedded inside the discount rate (WACC).
            </p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3.5 dark:bg-slate-900">
            <h3 className="font-semibold text-slate-900 dark:text-white">
              4. Reproducible Monte Carlo PCG64
            </h3>
            <p className="mt-1">
              Simulations run via NumPy <code className="font-mono">Generator(PCG64(seed))</code> (default seed 42), supporting independent or Gaussian-copula correlated draws across Uniform, Triangular, Normal, and Lognormal distributions.
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
