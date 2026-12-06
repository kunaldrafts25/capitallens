import { zodResolver } from "@hookform/resolvers/zod";
import {
  Copy,
  Download,
  FileJson,
  FileUp,
  Plus,
  RefreshCw,
  Search,
  Trash2,
} from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { CheckboxField, TextArea, TextInput } from "../components/ui/Input";
import { LoadingState } from "../components/ui/LoadingState";
import { Modal } from "../components/ui/Modal";
import { SelectField } from "../components/ui/Select";
import { useProjectContext } from "../context/ProjectContext";
import { useSettings } from "../context/SettingsContext";
import {
  useCloneProjectMutation,
  useCreateProjectMutation,
  useDeleteProjectMutation,
  useSeedBenchmarkMutation,
  useUpdateProjectMutation,
} from "../hooks/useCapitalLensQueries";
import {
  createProjectTemplate,
  projectMetaFormSchema,
  type ProjectMetaFormValues,
} from "../schemas/forms";
import { api } from "../services/endpoints";
import type { CashFlowMode, CurrencyCode, ProjectResponse } from "../types/domain";
import { downloadBlob, downloadTextFile } from "../utils/csv";
import { formatCurrency, formatDateTime, formatDecimalPercent } from "../utils/format";

export function ProjectsPage() {
  const navigate = useNavigate();
  const { projects, isLoadingProjects, projectsError, activeProjectId, setActiveProjectId } =
    useProjectContext();
  const { resolveDisplayCurrency, settings } = useSettings();

  const [search, setSearch] = useState("");
  const [modeFilter, setModeFilter] = useState<string>("all");
  const [createOpen, setCreateOpen] = useState(false);
  const [editingProject, setEditingProject] = useState<ProjectResponse | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<ProjectResponse | null>(null);
  const [importTargetId, setImportTargetId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const createMutation = useCreateProjectMutation();
  const updateMutation = useUpdateProjectMutation(editingProject?.id ?? "");
  const deleteMutation = useDeleteProjectMutation();
  const cloneMutation = useCloneProjectMutation();
  const seedMutation = useSeedBenchmarkMutation();

  const [newProjectMode, setNewProjectMode] = useState<CashFlowMode>("mode_a_direct");
  const [newProjectCurrency, setNewProjectCurrency] = useState<CurrencyCode>("INR");

  const form = useForm<ProjectMetaFormValues>({
    resolver: zodResolver(projectMetaFormSchema),
    defaultValues: {
      name: "",
      code: "",
      category: "Operations Automation",
      description: "",
      organization_label: "Hypothetical Financial Services Organization",
      is_hypothetical: true,
      tags_text: "automation, hypothetical",
    },
  });

  const filteredProjects = useMemo(() => {
    const q = search.trim().toLowerCase();
    return projects.filter((p) => {
      if (modeFilter !== "all" && p.assumptions.mode !== modeFilter) return false;
      if (!q) return true;
      return (
        p.name.toLowerCase().includes(q) ||
        p.category.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q) ||
        p.tags.some((t) => t.toLowerCase().includes(q))
      );
    });
  }, [projects, search, modeFilter]);

  const openCreateModal = () => {
    setActionError(null);
    setEditingProject(null);
    setNewProjectMode("mode_a_direct");
    setNewProjectCurrency("INR");
    form.reset({
      name: "",
      code: "",
      category: "Operations Automation",
      description:
        "Hypothetical capital budgeting feasibility evaluation for operational automation.",
      organization_label: "Hypothetical Financial Services Organization",
      is_hypothetical: true,
      tags_text: "automation, npv, irr",
    });
    setCreateOpen(true);
  };

  const openEditModal = (project: ProjectResponse) => {
    setActionError(null);
    setEditingProject(project);
    form.reset({
      name: project.name,
      code: project.code ?? "",
      category: project.category,
      description: project.description,
      organization_label: project.organization_label,
      is_hypothetical: project.is_hypothetical,
      tags_text: project.tags.join(", "),
    });
    setCreateOpen(true);
  };

  const onSubmitProjectForm = form.handleSubmit(async (values) => {
    setActionError(null);
    const tags = values.tags_text
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      if (editingProject) {
        await updateMutation.mutateAsync({
          name: values.name,
          code: values.code || null,
          category: values.category,
          description: values.description,
          organization_label: values.organization_label,
          is_hypothetical: values.is_hypothetical,
          tags,
        });
        setFeedback(`Updated project "${values.name}".`);
      } else {
        const template = createProjectTemplate({
          name: values.name,
          code: values.code || null,
          category: values.category,
          description: values.description,
          organization_label: values.organization_label,
          is_hypothetical: values.is_hypothetical,
          tags,
        });
        template.assumptions.mode = newProjectMode;
        template.assumptions.currency = newProjectCurrency;
        const created = await createMutation.mutateAsync(template);
        setActiveProjectId(created.id, false);
        setFeedback(`Created project "${created.name}".`);
      }
      setCreateOpen(false);
    } catch (err) {
      setActionError(err);
    }
  });

  const handleSeedBenchmark = async () => {
    setActionError(null);
    try {
      const seeded = await seedMutation.mutateAsync();
      setFeedback(`Benchmark projects restored (${seeded.length} total projects in workspace).`);
    } catch (err) {
      setActionError(err);
    }
  };

  const handleClone = async (project: ProjectResponse) => {
    setActionError(null);
    try {
      const cloned = await cloneMutation.mutateAsync(project.id);
      setActiveProjectId(cloned.id, false);
      setFeedback(`Duplicated "${project.name}" as "${cloned.name}".`);
    } catch (err) {
      setActionError(err);
    }
  };

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    setActionError(null);
    try {
      await deleteMutation.mutateAsync(deleteTarget.id);
      setFeedback(`Deleted project "${deleteTarget.name}".`);
      setDeleteTarget(null);
    } catch (err) {
      setActionError(err);
    }
  };

  const handleDownloadTemplate = async (format: "csv" | "xlsx") => {
    setActionError(null);
    try {
      const res =
        format === "csv"
          ? await api.downloadCsvTemplate()
          : await api.downloadXlsxTemplate();
      downloadBlob(res.filename, res.blob);
    } catch (err) {
      setActionError(err);
    }
  };

  const handleImportFile = async (file: File) => {
    if (!importTargetId) return;
    setActionError(null);
    try {
      const imported = await api.importCashFlows(importTargetId, file);
      setActiveProjectId(imported.project.id, false);
      const warnSuffix =
        imported.warnings.length > 0
          ? ` Warnings: ${imported.warnings.join(" ")}`
          : "";
      setFeedback(
        `Imported ${imported.imported_rows} period rows (${imported.sanitized_cells} sanitized cells) from "${file.name}" into "${imported.project.name}".${warnSuffix}`,
      );
    } catch (err) {
      setActionError(err);
    } finally {
      setImportTargetId(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleExportConfigJson = (project: ProjectResponse) => {
    const slug = project.name.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    downloadTextFile(
      `${slug}_config.json`,
      JSON.stringify(project, null, 2),
      "application/json;charset=utf-8",
    );
  };

  if (isLoadingProjects) {
    return <LoadingState label="Loading Investment Projects..." />;
  }

  return (
    <div className="space-y-5">
      <HypotheticalNotice />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Investment Projects
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Manage capital budgeting proposals, clone scenarios, import Year 0..N schedules, or restore canonical benchmark anchors.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleDownloadTemplate("csv")}
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            CSV Template
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleDownloadTemplate("xlsx")}
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            XLSX Template
          </Button>
          <Button
            variant="outline"
            size="sm"
            loading={seedMutation.isPending}
            onClick={() => void handleSeedBenchmark()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Reset Benchmark Case
          </Button>
          <Button size="sm" onClick={openCreateModal}>
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            New Project
          </Button>
        </div>
      </div>

      {Boolean(projectsError) && <ErrorBanner error={projectsError} />}
      {Boolean(actionError) && <ErrorBanner error={actionError} />}
      {feedback && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {feedback}
        </div>
      )}

      {/* Search & Filter Bar */}
      <Card>
        <CardContent className="flex flex-wrap items-end gap-4">
          <div className="min-w-[240px] flex-1">
            <div className="relative">
              <Search
                className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="search"
                aria-label="Search investment projects"
                placeholder="Search by project name, category, description, or tag..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="h-9 w-full rounded-lg border border-slate-300 bg-white pr-3 pl-9 text-sm text-slate-900 focus:border-[#0F766E] focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
              />
            </div>
          </div>
          <div className="w-52">
            <SelectField
              label="Cash Flow Mode"
              value={modeFilter}
              onChange={(e) => setModeFilter(e.target.value)}
              options={[
                { value: "all", label: "All Modes" },
                { value: "mode_a_direct", label: "Mode A — Direct" },
                { value: "mode_b_detailed_fcf", label: "Mode B — Detailed FCF" },
              ]}
            />
          </div>
        </CardContent>
      </Card>

      {/* Hidden File Input for CSV/XLSX Import */}
      <input
        ref={fileInputRef}
        type="file"
        accept=".csv,.xlsx"
        aria-label="Upload cash flows CSV or XLSX"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void handleImportFile(f);
        }}
      />

      {filteredProjects.length === 0 ? (
        <EmptyState
          title="No matching investment projects"
          description="Try clearing your filters, create a new project, or restore the canonical benchmark cases."
          action={
            <Button onClick={() => void handleSeedBenchmark()}>
              Reset Benchmark Case
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {filteredProjects.map((project) => {
            const isActive = project.id === activeProjectId;
            const summary = project.latest_summary;
            const currency = resolveDisplayCurrency(project.assumptions.currency);
            return (
              <Card
                key={project.id}
                className={
                  isActive
                    ? "ring-2 ring-[#0F766E] dark:ring-emerald-500"
                    : undefined
                }
              >
                <CardHeader>
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <CardTitle>{project.name}</CardTitle>
                      {project.is_benchmark && <Badge variant="navy">Benchmark</Badge>}
                      {project.is_hypothetical && (
                        <Badge variant="teal">Hypothetical</Badge>
                      )}
                      {isActive && <Badge variant="success">Active</Badge>}
                    </div>
                    <CardDescription>
                      {project.category} •{" "}
                      {project.assumptions.mode === "mode_a_direct"
                        ? "Mode A Direct"
                        : "Mode B Detailed FCF"}{" "}
                      • Updated {formatDateTime(project.updated_at)}
                    </CardDescription>
                  </div>
                </CardHeader>

                <CardContent className="space-y-4">
                  <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                    {project.description}
                  </p>

                  <dl className="grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-3 text-xs sm:grid-cols-4 dark:bg-slate-900">
                    <div>
                      <dt className="text-slate-500 dark:text-slate-400">Outlay</dt>
                      <dd className="mt-0.5 font-semibold tabular-nums">
                        {formatCurrency(project.assumptions.initial_outlay, currency, 0)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-slate-500 dark:text-slate-400">Hurdle</dt>
                      <dd className="mt-0.5 font-semibold tabular-nums">
                        {formatDecimalPercent(project.assumptions.discount_rate, 2)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-slate-500 dark:text-slate-400">NPV</dt>
                      <dd
                        className={`mt-0.5 font-semibold tabular-nums ${
                          (summary?.npv ?? 0) >= 0
                            ? "text-emerald-700 dark:text-emerald-400"
                            : "text-rose-700 dark:text-rose-400"
                        }`}
                      >
                        {summary
                          ? formatCurrency(
                              summary.npv,
                              currency,
                              settings.currencyFractionDigits,
                            )
                          : "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-slate-500 dark:text-slate-400">IRR</dt>
                      <dd className="mt-0.5 font-semibold tabular-nums">
                        {summary ? formatDecimalPercent(summary.irr, 2) : "—"}
                      </dd>
                    </div>
                  </dl>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex flex-wrap gap-1.5">
                      <Button
                        size="sm"
                        variant={isActive ? "secondary" : "primary"}
                        onClick={() => {
                          setActiveProjectId(project.id, false);
                          navigate(`/projects/${project.id}/assumptions`);
                        }}
                      >
                        Open Workspace
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => openEditModal(project)}
                      >
                        Edit Info
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        loading={cloneMutation.isPending}
                        onClick={() => void handleClone(project)}
                      >
                        <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                        Duplicate
                      </Button>
                    </div>

                    <div className="flex flex-wrap gap-1.5">
                      <Button
                        size="sm"
                        variant="ghost"
                        title="Import CSV or XLSX cash flows"
                        onClick={() => {
                          setImportTargetId(project.id);
                          fileInputRef.current?.click();
                        }}
                      >
                        <FileUp className="h-3.5 w-3.5" aria-hidden="true" />
                        Import CF
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        title="Export project JSON config"
                        onClick={() => handleExportConfigJson(project)}
                      >
                        <FileJson className="h-3.5 w-3.5" aria-hidden="true" />
                        JSON
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={Boolean(project.is_locked)}
                        title={
                          project.is_locked
                            ? "Canonical benchmark anchor is protected from deletion"
                            : "Delete project"
                        }
                        className="text-rose-700 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/40"
                        onClick={() => setDeleteTarget(project)}
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        {project.is_locked ? "Locked" : "Delete"}
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* Create / Edit Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={editingProject ? "Edit Project Metadata" : "Create Investment Project"}
        description={
          editingProject
            ? "Update project details. Financial assumptions are edited in the Assumptions Workspace."
            : "Creates a new capital budgeting model initialized with benchmark defaults."
        }
        footer={
          <>
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              form="project-meta-form"
              loading={createMutation.isPending || updateMutation.isPending}
            >
              {editingProject ? "Save Changes" : "Create Project"}
            </Button>
          </>
        }
      >
        <form id="project-meta-form" onSubmit={onSubmitProjectForm} className="space-y-3.5">
          <TextInput
            label="Project Name"
            placeholder="e.g. Pricing Operations Automation Phase 2"
            error={form.formState.errors.name?.message}
            {...form.register("name")}
          />
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <TextInput
              label="Project Code (Optional)"
              placeholder="e.g. CAP-2026-01"
              error={form.formState.errors.code?.message}
              {...form.register("code")}
            />
            <TextInput
              label="Category"
              error={form.formState.errors.category?.message}
              {...form.register("category")}
            />
          </div>
          <TextInput
            label="Organization Label"
            error={form.formState.errors.organization_label?.message}
            {...form.register("organization_label")}
          />
          <TextArea
            label="Description"
            error={form.formState.errors.description?.message}
            {...form.register("description")}
          />
          {!editingProject && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <SelectField
                label="Modeling Mode"
                value={newProjectMode}
                onChange={(e) => setNewProjectMode(e.target.value as CashFlowMode)}
                options={[
                  { value: "mode_a_direct", label: "Mode A — Direct Cash Flows" },
                  { value: "mode_b_detailed_fcf", label: "Mode B — Detailed Unlevered FCF" },
                ]}
              />
              <SelectField
                label="Base Currency"
                value={newProjectCurrency}
                onChange={(e) => setNewProjectCurrency(e.target.value as CurrencyCode)}
                options={[
                  { value: "INR", label: "INR (₹)" },
                  { value: "USD", label: "USD ($)" },
                  { value: "EUR", label: "EUR (€)" },
                  { value: "GBP", label: "GBP (£)" },
                ]}
              />
            </div>
          )}
          <TextInput
            label="Tags (comma-separated)"
            error={form.formState.errors.tags_text?.message}
            {...form.register("tags_text")}
          />
          <CheckboxField
            label="Label as Hypothetical Case Study"
            description="Required for academic / illustrative financial services automation models."
            {...form.register("is_hypothetical")}
          />
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Confirm Project Deletion"
        description="This permanently removes the project and its saved scenarios, WACC configuration, and simulation history."
        footer={
          <>
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={deleteMutation.isPending}
              onClick={() => void handleDeleteConfirm()}
            >
              Confirm Delete
            </Button>
          </>
        }
      >
        <p className="text-sm text-slate-700 dark:text-slate-300">
          Are you sure you want to delete{" "}
          <strong className="font-semibold text-slate-900 dark:text-white">
            {deleteTarget?.name}
          </strong>
          ?
        </p>
      </Modal>
    </div>
  );
}
