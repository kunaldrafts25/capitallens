"""Build and execute CapitalLens_Research_Analysis.ipynb via nbformat + jupyter_client."""

from __future__ import annotations

import sys
from pathlib import Path

import jupyter_client
import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook, new_output


def build_research_notebook() -> nbformat.NotebookNode:
    """Create the CapitalLens academic & quantitative verification notebook."""
    cells = [
        new_markdown_cell(
            "# CapitalLens — Reproducible Financial Feasibility & Research Notebook\n\n"
            "**Academic Context**: Manipal Academy of Higher Education (MAHE) | "
            "MBA Finance, Semester 4 | Course **MBO649 — Capstone Project, Track 2B** | "
            "Student: **Sweta Kumari**  \n"
            "**Reference Courses**: *Introduction to Finance: The Basics* (UIUC) & "
            "*Corporate Finance Essentials* (IESE Business School, Module 6)  \n"
            "**Report Title**: *Financial Feasibility and Investment Evaluation of Pricing "
            "Operations Automation Using NPV and IRR* (Annexure 6 Format)\n\n"
            "> **Case Study Integrity Notice**: All financial figures, assumptions, and "
            "workflows evaluate a **hypothetical financial services organization**. "
            "No real-world confidential corporate or HSBC dataset is claimed or used."
        ),
        new_code_cell(
            "import json\n"
            "import math\n"
            "import sys\n"
            "from pathlib import Path\n\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "from IPython.display import Image, display\n\n"
            "ROOT = Path.cwd().resolve()\n"
            "if not (ROOT / 'research').exists():\n"
            "    ROOT = ROOT.parent\n"
            "if not (ROOT / 'research').exists():\n"
            "    ROOT = Path(r'e:\\sw')\n"
            "sys.path.insert(0, str(ROOT / 'backend'))\n"
            "sys.path.insert(0, str(ROOT / 'research' / 'verification'))\n\n"
            "print('Workspace Root:', ROOT)\n"
            "assump_path = ROOT / 'research' / 'assumptions' / 'case_study_assumptions.json'\n"
            "assumptions = json.loads(assump_path.read_text(encoding='utf-8'))\n"
            "print('Hypothetical Case:', assumptions['case_study_integrity']['is_hypothetical'])"
        ),
        new_markdown_cell(
            "## 1. Canonical Simplified Benchmark (Mode A Direct) & Cash Flow Schedule"
        ),
        new_code_cell(
            "base_df = pd.read_csv(ROOT / 'research' / 'datasets' / 'base_case_assumptions.csv')\n"
            "cols = ['parameter_key', 'parameter_label', 'value', 'unit', 'rationale']\n"
            "display(base_df[cols])\n\n"
            "cf_df = pd.read_csv(ROOT / 'research' / 'datasets' / 'annual_cash_flows.csv')\n"
            "display(cf_df)\n\n"
            "base_p = ROOT / 'research' / 'results' / 'base_case_results.json'\n"
            "base_res = json.loads(base_p.read_text(encoding='utf-8'))\n"
            "print(f\"Mode A Benchmark NPV: ₹{base_res['npv']:,.2f}\")\n"
            "print(f\"Mode A Benchmark IRR: {base_res['irr']*100:.6f}% "
            '(status=" + str(base_res[\'irr_status\']) + ")")\n'
            "print(f\"Simple Payback: {base_res['simple_payback_years']:.6f} yrs | \"\n"
            "      f\"Disc Payback: {base_res['discounted_payback_years']:.6f} yrs\")\n"
            "print(f\"Profitability Index: {base_res['profitability_index']:.8f}\")"
        ),
        new_markdown_cell(
            "## 2. Detailed Mode B Unlevered Free Cash Flow (FCF) Model & WACC Cross-Check"
        ),
        new_code_cell(
            "mb_p = ROOT / 'research' / 'datasets' / 'detailed_case_assumptions.csv'\n"
            "mb_df = pd.read_csv(mb_p)\n"
            "mb_cols = ['parameter_key', 'value', 'unit', 'category', 'rationale']\n"
            "display(mb_df[mb_cols].head(16))\n\n"
            "det_p = ROOT / 'research' / 'results' / 'detailed_case_results.json'\n"
            "detailed_res = json.loads(det_p.read_text(encoding='utf-8'))\n"
            "mb_val = detailed_res['valuation']\n"
            "print(f\"Mode B Detailed NPV: ₹{mb_val['npv']:,.2f}\")\n"
            "print(f\"Mode B IRR: {mb_val['irr']*100:.6f}% | MIRR: {mb_val['mirr']*100:.6f}%\")\n"
            "print(f\"Mode B PI: {mb_val['profitability_index']:.6f} | \"\n"
            "      f\"Simple PB: {mb_val['simple_payback_years']:.4f} yrs | \"\n"
            "      f\"Disc PB: {mb_val['discounted_payback_years']:.4f} yrs\")\n"
            "print('CAPM+WACC Benchmark:', json.dumps(detailed_res['wacc_reference'], indent=2))\n"
            "fig1 = ROOT / 'research' / 'figures' / 'fig1_cash_flow_and_pv_profile.png'\n"
            "display(Image(filename=str(fig1)))"
        ),
        new_markdown_cell("## 3. Scenario Analysis (Pessimistic, Base, Optimistic)"),
        new_code_cell(
            "scen_df = pd.read_csv(ROOT / 'research' / 'results' / 'scenario_results.csv')\n"
            "display(scen_df)\n"
            "fig2 = ROOT / 'research' / 'figures' / 'fig2_scenario_npv_irr_comparison.png'\n"
            "display(Image(filename=str(fig2)))"
        ),
        new_markdown_cell("## 4. Sensitivity Tornado, 2-Way Matrix & Root-Solved Break-Even"),
        new_code_cell(
            "sens_df = pd.read_csv(ROOT / 'research' / 'results' / 'sensitivity_results.csv')\n"
            "display(sens_df)\n\n"
            "be_p = ROOT / 'research' / 'results' / 'breakeven_results.json'\n"
            "be_res = json.loads(be_p.read_text(encoding='utf-8'))\n"
            "display(pd.DataFrame(be_res['items']))\n"
            "fig3 = ROOT / 'research' / 'figures' / 'fig3_sensitivity_tornado_and_heatmap.png'\n"
            "display(Image(filename=str(fig3)))"
        ),
        new_markdown_cell("## 5. Monte Carlo Risk Simulation (10,000 Iterations, Seed = 42)"),
        new_code_cell(
            "mc_p = ROOT / 'research' / 'results' / 'monte_carlo_summary.json'\n"
            "mc_res = json.loads(mc_p.read_text(encoding='utf-8'))\n"
            "keys = [\n"
            "    'iterations', 'seed', 'correlation_mode', 'mean_npv', 'median_npv',\n"
            "    'std_npv', 'prob_npv_positive', 'prob_irr_above_hurdle',\n"
            "    'var_5_pct', 'cvar_5_pct', 'percentiles',\n"
            "]\n"
            "summary_view = {k: mc_res[k] for k in keys}\n"
            "print(json.dumps(summary_view, indent=2))\n"
            "print('Disclaimer:', mc_res['disclaimer'])\n"
            "fig4 = ROOT / 'research' / 'figures' / 'fig4_monte_carlo_npv_risk.png'\n"
            "display(Image(filename=str(fig4)))"
        ),
        new_markdown_cell(
            "## 6. IRR Limitations Laboratory (All 7 Canonical Cases) & Reconciliation"
        ),
        new_code_cell(
            "irr_p = ROOT / 'research' / 'results' / 'irr_limitation_results.json'\n"
            "irr_lab_res = json.loads(irr_p.read_text(encoding='utf-8'))\n"
            "rows_summary = []\n"
            "for c in irr_lab_res['cases']:\n"
            "    for opt in c['options']:\n"
            "        v = opt['valuation']\n"
            "        rows_summary.append({\n"
            "            'case_id': c['case_id'],\n"
            "            'option': opt['label'],\n"
            "            'npv': v['npv'],\n"
            "            'irr': v['irr'],\n"
            "            'irr_status': v['irr_status'],\n"
            "            'irr_roots': v['irr_roots'],\n"
            "            'mirr': v['mirr'],\n"
            "            'crossover_rate': c['crossover_rate'],\n"
            "            'npv_choice': c['npv_recommended_choice'],\n"
            "        })\n"
            "display(pd.DataFrame(rows_summary))\n"
            "fig5 = ROOT / 'research' / 'figures' / 'fig5_irr_limitations_profiles.png'\n"
            "display(Image(filename=str(fig5)))"
        ),
        new_markdown_cell("## 7. Independent Mathematical Verification & Final Recommendation"),
        new_code_cell(
            "rec_p = ROOT / 'research' / 'verification' / 'reconciliation_report.json'\n"
            "rec_report = json.loads(rec_p.read_text(encoding='utf-8'))\n"
            "print('Reconciliation Status:', rec_report['status'])\n"
            "passed = rec_report['passed_checks']\n"
            "total = rec_report['total_checks']\n"
            "print(f'Checks Passed: {passed}/{total}')\n"
            "fin_p = ROOT / 'research' / 'results' / 'final_recommendation.json'\n"
            "final_rec = json.loads(fin_p.read_text(encoding='utf-8'))\n"
            "ma = final_rec['mode_a_benchmark']\n"
            "mb = final_rec['mode_b_detailed']\n"
            "print('Mode A Verdict:', ma['verdict'], '| Score:', ma['confidence_score'])\n"
            "print('Mode B Verdict:', mb['verdict'], '| Score:', mb['confidence_score'])\n"
            "print('Executive Summary:', ma['headline'])"
        ),
    ]
    ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    nb = new_notebook(
        cells=cells,
        metadata={
            "kernelspec": {
                "display_name": "Python 3 (CapitalLens venv)",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": ver,
            },
        },
    )
    return nb


def execute_notebook(
    nb: nbformat.NotebookNode, cwd: Path, timeout_per_cell: int = 90
) -> nbformat.NotebookNode:
    """Execute every code cell using jupyter_client KernelManager + venv ipykernel."""
    km = jupyter_client.KernelManager()
    km.kernel_cmd = [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"]
    km.start_kernel(cwd=str(cwd))
    kc = km.client()
    kc.start_channels()
    try:
        kc.wait_for_ready(timeout=30)
        exec_count = 0
        for cell in nb.cells:
            if cell.cell_type != "code":
                continue
            exec_count += 1
            cell.execution_count = exec_count
            cell.outputs = []
            msg_id = kc.execute(cell.source, store_history=True)
            while True:
                msg = kc.get_iopub_msg(timeout=timeout_per_cell)
                if msg.get("parent_header", {}).get("msg_id") != msg_id:
                    continue
                mtype = msg["msg_type"]
                content = msg["content"]
                if mtype == "stream":
                    cell.outputs.append(
                        new_output(
                            output_type="stream",
                            name=content.get("name", "stdout"),
                            text=content.get("text", ""),
                        )
                    )
                elif mtype == "display_data":
                    cell.outputs.append(
                        new_output(
                            output_type="display_data",
                            data=content.get("data", {}),
                            metadata=content.get("metadata", {}),
                        )
                    )
                elif mtype == "execute_result":
                    cell.outputs.append(
                        new_output(
                            output_type="execute_result",
                            execution_count=content.get("execution_count", exec_count),
                            data=content.get("data", {}),
                            metadata=content.get("metadata", {}),
                        )
                    )
                elif mtype == "error":
                    cell.outputs.append(
                        new_output(
                            output_type="error",
                            ename=content.get("ename", "Error"),
                            evalue=content.get("evalue", ""),
                            traceback=content.get("traceback", []),
                        )
                    )
                    err_name = content.get("ename")
                    err_val = content.get("evalue")
                    raise RuntimeError(f"Notebook cell {exec_count} failed: {err_name}: {err_val}")
                elif mtype == "status" and content.get("execution_state") == "idle":
                    break
    finally:
        kc.stop_channels()
        km.shutdown_kernel(now=True)

    nbformat.validate(nb)
    return nb


def build_and_execute_notebook(output_path: Path, cwd: Path) -> Path:
    """Build, execute, validate, and write the executed .ipynb notebook."""
    nb = build_research_notebook()
    executed = execute_notebook(nb, cwd=cwd)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        nbformat.write(executed, f)
    return output_path
