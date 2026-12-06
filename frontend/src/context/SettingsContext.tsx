import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { CurrencyCode } from "../types/domain";
export interface DefaultDecisionTolerances {
  max_payback_years: number;
  max_negative_npv_prob: number;
  npv_breakeven_tolerance: number;
  min_pi: number;
}

export interface AppSettings {
  displayCurrencyOverride: CurrencyCode | "PROJECT";
  currencyFractionDigits: 0 | 2;
  rateFractionDigits: 2 | 4;
  defaultDecisionPreferences: DefaultDecisionTolerances;
}

const DEFAULT_SETTINGS: AppSettings = {
  displayCurrencyOverride: "PROJECT",
  currencyFractionDigits: 2,
  rateFractionDigits: 2,
  defaultDecisionPreferences: {
    max_payback_years: 4.0,
    max_negative_npv_prob: 0.25,
    npv_breakeven_tolerance: 10000,
    min_pi: 1.0,
  },
};

const STORAGE_KEY = "capitallens_settings_v1";

interface SettingsContextValue {
  settings: AppSettings;
  updateSettings: (patch: Partial<AppSettings>) => void;
  updateDecisionDefaults: (patch: Partial<DefaultDecisionTolerances>) => void;
  resetSettings: () => void;
  resolveDisplayCurrency: (projectCurrency?: CurrencyCode) => CurrencyCode;
}

const SettingsContext = createContext<SettingsContextValue | undefined>(undefined);

function loadInitialSettings(): AppSettings {
  if (typeof window === "undefined") return DEFAULT_SETTINGS;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_SETTINGS;
    const parsed = JSON.parse(raw) as Partial<AppSettings>;
    return {
      ...DEFAULT_SETTINGS,
      ...parsed,
      defaultDecisionPreferences: {
        ...DEFAULT_SETTINGS.defaultDecisionPreferences,
        ...(parsed.defaultDecisionPreferences ?? {}),
      },
    };
  } catch {
    return DEFAULT_SETTINGS;
  }
}

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<AppSettings>(loadInitialSettings);

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch {
      // Ignore storage errors
    }
  }, [settings]);

  const updateSettings = useCallback((patch: Partial<AppSettings>) => {
    setSettings((prev) => ({ ...prev, ...patch }));
  }, []);

  const updateDecisionDefaults = useCallback(
    (patch: Partial<DefaultDecisionTolerances>) => {
      setSettings((prev) => ({
        ...prev,
        defaultDecisionPreferences: {
          ...prev.defaultDecisionPreferences,
          ...patch,
        },
      }));
    },
    [],
  );

  const resetSettings = useCallback(() => {
    setSettings(DEFAULT_SETTINGS);
  }, []);

  const resolveDisplayCurrency = useCallback(
    (projectCurrency: CurrencyCode = "INR"): CurrencyCode => {
      if (settings.displayCurrencyOverride === "PROJECT") {
        return projectCurrency;
      }
      return settings.displayCurrencyOverride;
    },
    [settings.displayCurrencyOverride],
  );

  const value = useMemo(
    () => ({
      settings,
      updateSettings,
      updateDecisionDefaults,
      resetSettings,
      resolveDisplayCurrency,
    }),
    [settings, updateSettings, updateDecisionDefaults, resetSettings, resolveDisplayCurrency],
  );

  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

export function useSettings(): SettingsContextValue {
  const ctx = useContext(SettingsContext);
  if (!ctx) {
    throw new Error("useSettings must be used within SettingsProvider");
  }
  return ctx;
}
