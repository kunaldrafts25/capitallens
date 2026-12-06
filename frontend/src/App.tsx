import { formatDecimalPercent, formatINR } from "./utils/formatters";

export function App() {
  return (
    <main className="min-h-screen bg-slate-50 px-6 py-10 text-slate-900">
      <div className="mx-auto max-w-4xl rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <p className="text-xs font-semibold tracking-wider text-indigo-600 uppercase">
          Hypothetical Financial Services Case Study
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">CapitalLens</h1>
        <p className="mt-1 text-slate-600">
          Intelligent Capital Budgeting and Investment Decision Support
        </p>
        <dl className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="rounded-lg bg-slate-50 p-4">
            <dt className="text-xs text-slate-500">Benchmark Outlay</dt>
            <dd className="mt-1 text-lg font-semibold">{formatINR(2500000, 0)}</dd>
          </div>
          <div className="rounded-lg bg-slate-50 p-4">
            <dt className="text-xs text-slate-500">Benchmark NPV (12%)</dt>
            <dd className="mt-1 text-lg font-semibold text-emerald-700">
              {formatINR(203582.15)}
            </dd>
          </div>
          <div className="rounded-lg bg-slate-50 p-4">
            <dt className="text-xs text-slate-500">Benchmark IRR</dt>
            <dd className="mt-1 text-lg font-semibold">{formatDecimalPercent(0.15238237, 2)}</dd>
          </div>
        </dl>
      </div>
    </main>
  );
}

export default App;
