import {
  Activity,
  BarChart3,
  BookOpen,
  Calculator,
  ChevronRight,
  Dice5,
  FileSpreadsheet,
  FileText,
  FlaskConical,
  FolderKanban,
  GitCompare,
  Layers,
  LayoutDashboard,
  Menu,
  Moon,
  Percent,
  Settings,
  Sliders,
  Sun,
  X,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { useProjectContext } from "../../context/ProjectContext";
import { useTheme } from "../../context/ThemeContext";
import { HypotheticalNotice } from "../common/HypotheticalNotice";

interface NavItem {
  label: string;
  to: string;
  icon: typeof LayoutDashboard;
  requiresProject?: boolean;
}

interface NavGroup {
  heading: string;
  items: NavItem[];
}

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const { isDark, toggleTheme } = useTheme();
  const location = useLocation();
  const {
    projects,
    activeProjectId,
    activeProject,
    setActiveProjectId,
    scenarios,
    activeScenarioName,
    setActiveScenarioName,
  } = useProjectContext();

  const pid = activeProjectId ?? "none";

  const navGroups: NavGroup[] = [
    {
      heading: "Overview",
      items: [
        { label: "Executive Dashboard", to: "/", icon: LayoutDashboard },
        { label: "Investment Projects", to: "/projects", icon: FolderKanban },
      ],
    },
    {
      heading: "Modeling & Valuation",
      items: [
        {
          label: "Assumptions Workspace",
          to: `/projects/${pid}/assumptions`,
          icon: Sliders,
          requiresProject: true,
        },
        {
          label: "Cash Flow Model",
          to: `/projects/${pid}/cash-flows`,
          icon: FileSpreadsheet,
          requiresProject: true,
        },
        {
          label: "Capital Valuation",
          to: `/projects/${pid}/valuation`,
          icon: Calculator,
          requiresProject: true,
        },
        {
          label: "Cost of Capital (WACC)",
          to: `/projects/${pid}/wacc`,
          icon: Percent,
          requiresProject: true,
        },
      ],
    },
    {
      heading: "Risk & Sensitivity",
      items: [
        {
          label: "Scenario Analysis",
          to: `/projects/${pid}/scenarios`,
          icon: Layers,
          requiresProject: true,
        },
        {
          label: "Sensitivity & Break-Even",
          to: `/projects/${pid}/sensitivity`,
          icon: Activity,
          requiresProject: true,
        },
        {
          label: "Monte Carlo Lab",
          to: `/projects/${pid}/monte-carlo`,
          icon: Dice5,
          requiresProject: true,
        },
      ],
    },
    {
      heading: "Governance & Theory",
      items: [
        { label: "IRR Limitations Lab", to: "/irr-lab", icon: FlaskConical },
        { label: "Investment Comparison", to: "/compare", icon: GitCompare },
        {
          label: "Decision Report",
          to: `/projects/${pid}/report`,
          icon: FileText,
          requiresProject: true,
        },
        { label: "Research & Evidence", to: "/research", icon: BookOpen },
        { label: "Settings & Methodology", to: "/settings", icon: Settings },
      ],
    },
  ];

  const renderNavLinks = (onNavigate?: () => void) => (
    <nav aria-label="Primary Navigation" className="space-y-5 px-3 py-4">
      {navGroups.map((group) => (
        <div key={group.heading}>
          <p className="px-2.5 text-[11px] font-semibold tracking-wider text-slate-400 uppercase dark:text-slate-500">
            {group.heading}
          </p>
          <ul className="mt-1.5 space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              const disabled = Boolean(item.requiresProject && !activeProjectId);
              if (disabled) {
                return (
                  <li key={item.label}>
                    <span className="flex cursor-not-allowed items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-400 dark:text-slate-600">
                      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span className="truncate">{item.label}</span>
                    </span>
                  </li>
                );
              }

              return (
                <li key={item.label}>
                  <NavLink
                    to={item.to}
                    end={item.to === "/"}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      `flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors ${
                        isActive
                          ? "bg-[#0F766E] text-white shadow-2xs dark:bg-emerald-600"
                          : "text-slate-700 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800/70 dark:hover:text-white"
                      }`
                    }
                  >
                    <span className="flex min-w-0 items-center gap-2.5">
                      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span className="truncate">{item.label}</span>
                    </span>
                    <ChevronRight className="h-3 w-3 shrink-0 opacity-40" aria-hidden="true" />
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-[#0B132B] dark:text-slate-100">
      {/* Mobile Sidebar Overlay */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 flex w-72 flex-col border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-[#0F172A]">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3.5 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0B132B] text-emerald-400 dark:bg-emerald-600 dark:text-white">
                  <BarChart3 className="h-4 w-4" aria-hidden="true" />
                </div>
                <div>
                  <div className="text-sm font-bold tracking-tight">CapitalLens</div>
                  <div className="text-[10px] text-slate-500 dark:text-slate-400">
                    Capital Decision Workbench
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setMobileNavOpen(false)}
                aria-label="Close navigation menu"
                className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto">
              {renderNavLinks(() => setMobileNavOpen(false))}
            </div>
          </aside>
        </div>
      )}

      <div className="flex min-h-screen">
        {/* Desktop Sidebar */}
        <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex dark:border-slate-800 dark:bg-[#0F172A]">
          <div className="flex items-center gap-2.5 border-b border-slate-200 px-4 py-4 dark:border-slate-800">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#0B132B] text-emerald-400 dark:bg-emerald-600 dark:text-white">
              <BarChart3 className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <div className="text-sm font-bold tracking-tight text-slate-900 dark:text-white">
                CapitalLens
              </div>
              <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                Capital Budgeting DSS
              </div>
            </div>
          </div>
          <div className="flex-1 overflow-y-auto">{renderNavLinks()}</div>
          <div className="border-t border-slate-200 px-4 py-3 text-[11px] leading-relaxed text-slate-500 dark:border-slate-800 dark:text-slate-400">
            <div className="font-semibold text-slate-700 dark:text-slate-300">
              MAHE MBO649 • Track 2B
            </div>
            <div>MBA Finance Capstone • Sweta Kumari</div>
          </div>
        </aside>

        {/* Main Content Column */}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-xs dark:border-slate-800 dark:bg-[#0F172A]/95">
            <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
              <div className="flex items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => setMobileNavOpen(true)}
                  aria-label="Open navigation menu"
                  className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100 lg:hidden dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <Menu className="h-4 w-4" aria-hidden="true" />
                </button>
                <div className="flex flex-wrap items-center gap-2">
                  <div className="flex items-center gap-1.5">
                    <label
                      htmlFor="global-project-selector"
                      className="hidden text-xs font-medium text-slate-500 sm:inline dark:text-slate-400"
                    >
                      Project:
                    </label>
                    <select
                      id="global-project-selector"
                      aria-label="Active project"
                      value={activeProjectId ?? ""}
                      onChange={(e) => {
                        if (e.target.value) setActiveProjectId(e.target.value, true);
                      }}
                      disabled={projects.length === 0}
                      className="h-8 max-w-[230px] rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-800 focus:border-[#0F766E] focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                    >
                      {projects.length === 0 ? (
                        <option value="">No projects loaded</option>
                      ) : (
                        projects.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.name}
                          </option>
                        ))
                      )}
                    </select>
                  </div>

                  {scenarios.length > 0 && (
                    <div className="flex items-center gap-1.5">
                      <label
                        htmlFor="global-scenario-selector"
                        className="hidden text-xs font-medium text-slate-500 md:inline dark:text-slate-400"
                      >
                        Scenario:
                      </label>
                      <select
                        id="global-scenario-selector"
                        aria-label="Active scenario"
                        value={activeScenarioName}
                        onChange={(e) => setActiveScenarioName(e.target.value)}
                        className="h-8 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-800 focus:border-[#0F766E] focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                      >
                        {scenarios.map((s) => (
                          <option key={s.id} value={s.name}>
                            {s.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-2">
                {activeProject?.is_hypothetical !== false && (
                  <HypotheticalNotice project={activeProject} compact />
                )}
                <button
                  type="button"
                  onClick={toggleTheme}
                  aria-label={`Switch to ${isDark ? "light" : "dark"} mode`}
                  title={`Switch to ${isDark ? "light" : "dark"} mode`}
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  {isDark ? (
                    <>
                      <Sun className="h-3.5 w-3.5 text-amber-400" aria-hidden="true" />
                      <span className="hidden sm:inline">Light</span>
                    </>
                  ) : (
                    <>
                      <Moon className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
                      <span className="hidden sm:inline">Dark</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </header>

          <main
            data-route={location.pathname}
            className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-4 py-5 sm:px-6"
          >
            {children}
          </main>

          <footer className="border-t border-slate-200 bg-white px-6 py-3 text-xs text-slate-500 dark:border-slate-800 dark:bg-[#0F172A] dark:text-slate-400">
            <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2">
              <span>
                CapitalLens — Intelligent Capital Budgeting &amp; Investment Decision Support (Hypothetical Case Study)
              </span>
              <span>
                MAHE MBA Finance (Sem 4, MBO649 Track 2B) • Sweta Kumari
              </span>
            </div>
          </footer>
        </div>
      </div>
    </div>
  );
}
