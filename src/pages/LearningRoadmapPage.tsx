import { useMemo, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Circle,
  Clock,
  ExternalLink,
  Loader2,
  MessageSquare,
  Sparkles,
} from 'lucide-react';
import { useSkillora } from '../context/SkilloraContext';

export function LearningRoadmapPage() {
  const {
    resumes,
    selectedResumeId,
    setSelectedResumeId,
    jobs,
    selectedJobId,
    setSelectedJobId,
    latestAnalysis,
    roadmapSteps,
    generateRoadmapForSelection,
    updateRoadmapStepStatus,
    navigate,
  } = useSkillora();

  const [generating, setGenerating] = useState(false);
  const [updatingStepId, setUpdatingStepId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filterJobId, setFilterJobId] = useState<number | 'all'>('all');

  const activeResumeId = selectedResumeId ?? latestAnalysis?.resumeId ?? resumes[0]?.resume_id ?? null;
  const activeJobId = selectedJobId ?? latestAnalysis?.jobId ?? jobs[0]?.job_id ?? null;

  const visibleSteps = useMemo(() => {
    if (filterJobId === 'all') return roadmapSteps;
    return roadmapSteps.filter((s) => s.jobId === filterJobId);
  }, [filterJobId, roadmapSteps]);

  const completedCount = visibleSteps.filter((s) => s.status === 'completed').length;
  const progressPct =
    visibleSteps.length > 0 ? Math.round((completedCount / visibleSteps.length) * 100) : 0;
  const currentStep = visibleSteps.find((s) => s.status !== 'completed') ?? visibleSteps[0];

  const groupedByMilestone = visibleSteps.reduce<Record<string, typeof visibleSteps>>(
    (acc, step) => {
      acc[step.milestone] = acc[step.milestone] ?? [];
      acc[step.milestone].push(step);
      return acc;
    },
    {}
  );

  const handleGenerate = async () => {
    setError(null);
    if (!activeResumeId) {
      setError('Please upload a resume first before generating an AI learning roadmap.');
      return;
    }
    if (!activeJobId) {
      setError('Please select a target job role first.');
      return;
    }
    try {
      setGenerating(true);
      await generateRoadmapForSelection(activeResumeId, activeJobId);
      setFilterJobId(activeJobId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to generate learning roadmap.');
    } finally {
      setGenerating(false);
    }
  };

  const handleStatusChange = async (
    roadmapId: number | undefined,
    nextStatus: 'pending' | 'in_progress' | 'completed'
  ) => {
    if (!roadmapId) return;
    setError(null);
    try {
      setUpdatingStepId(roadmapId);
      await updateRoadmapStepStatus(roadmapId, nextStatus);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update roadmap step.');
    } finally {
      setUpdatingStepId(null);
    }
  };

  const selectedJobTitle =
    jobs.find((j) => j.job_id === activeJobId)?.job_title ?? 'Target Role';

  return (
    <div className="space-y-8">
      {/* Header & Generation Controls */}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <div>
          <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
            AI Personalized Learning Roadmap
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
            {selectedJobTitle} Preparation Track
          </h1>
          <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
            Ordered steps generated from your resume&apos;s skill gaps with curated resources.
            Progress is saved to SQLite and persists across refreshes.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          {resumes.length > 0 && (
            <select
              aria-label="Resume for roadmap generation"
              value={activeResumeId ?? ''}
              onChange={(e) => setSelectedResumeId(Number(e.target.value))}
              className="h-10 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-xs font-medium text-[#171512] dark:text-[#F7F4ED] max-w-[180px]"
            >
              {resumes.map((r) => (
                <option key={r.resume_id} value={r.resume_id}>
                  {r.file_name}
                </option>
              ))}
            </select>
          )}

          {jobs.length > 0 && (
            <select
              aria-label="Job role for roadmap generation"
              value={activeJobId ?? ''}
              onChange={(e) => {
                const jid = Number(e.target.value);
                setSelectedJobId(jid);
              }}
              className="h-10 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-xs font-medium text-[#171512] dark:text-[#F7F4ED]"
            >
              {jobs.map((job) => (
                <option key={job.job_id} value={job.job_id}>
                  {job.job_title}
                </option>
              ))}
            </select>
          )}

          <button
            type="button"
            disabled={generating}
            onClick={() => void handleGenerate()}
            className="inline-flex items-center gap-2 h-10 px-4 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-xs font-semibold transition-colors cursor-pointer disabled:opacity-60"
          >
            {generating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Generating…</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                <span>{roadmapSteps.length > 0 ? 'Regenerate AI Roadmap' : 'Generate AI Roadmap'}</span>
              </>
            )}
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-[#DC2626]/40 bg-[#DC2626]/10 px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-sm text-[#DC2626] dark:text-[#F87171]"
        >
          <span className="inline-flex items-center gap-2.5">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </span>
          {!generating && activeResumeId && activeJobId && (
            <button
              type="button"
              onClick={() => void handleGenerate()}
              className="text-xs font-semibold underline underline-offset-4 cursor-pointer"
            >
              Retry
            </button>
          )}
        </div>
      )}

      {visibleSteps.length === 0 ? (
        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-10 text-center space-y-4">
          <h2 className="font-display text-xl font-bold text-[#171512] dark:text-[#F7F4ED]">
            No learning roadmap generated yet
          </h2>
          <p className="text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-md mx-auto">
            {resumes.length === 0
              ? 'Upload a resume first, then generate your personalized AI learning roadmap.'
              : 'Click "Generate AI Roadmap" above to build an ordered study plan from your skill gaps.'}
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3">
            {resumes.length === 0 ? (
              <button
                type="button"
                onClick={() => navigate('analyze')}
                className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold cursor-pointer"
              >
                <span>Upload Resume</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </button>
            ) : (
              <button
                type="button"
                disabled={generating}
                onClick={() => void handleGenerate()}
                className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold cursor-pointer disabled:opacity-60"
              >
                {generating ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    <span>Generating AI Roadmap…</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" aria-hidden="true" />
                    <span>Generate AI Roadmap</span>
                  </>
                )}
              </button>
            )}
          </div>
        </div>
      ) : (
        <>
          {/* Overall Progress & Current Step Spotlight */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-5 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 flex flex-col justify-between space-y-5">
              <div>
                <p className="text-xs font-semibold text-[#787062] dark:text-[#8C8578]">
                  Completion Progress
                </p>
                <div className="mt-2 flex items-baseline justify-between">
                  <span className="font-mono tabular-nums text-4xl font-bold text-[#8C5E00] dark:text-[#F5B82E]">
                    {progressPct}%
                  </span>
                  <span className="font-mono tabular-nums text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                    {completedCount} / {visibleSteps.length} steps complete
                  </span>
                </div>
                <div
                  className="mt-3 h-2.5 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden"
                  role="progressbar"
                  aria-valuenow={progressPct}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-label="Learning roadmap completion progress"
                >
                  <div
                    className="h-full bg-[#D99B0E] dark:bg-[#F5B82E] transition-[width] duration-300"
                    style={{ width: `${progressPct}%` }}
                  />
                </div>
              </div>

              <div className="pt-4 border-t border-[#E4DDD0] dark:border-[#29241D] flex flex-wrap items-center justify-between gap-3">
                <span className="text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                  Ready to test verbal fluency?
                </span>
                <button
                  type="button"
                  onClick={() => navigate('interview')}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
                >
                  <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Start Interview Practice</span>
                </button>
              </div>
            </div>

            {currentStep && (
              <div className="lg:col-span-7 rounded-xl border border-[#D99B0E]/45 dark:border-[#F5B82E]/40 bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 flex flex-col justify-between space-y-5">
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
                      {completedCount === visibleSteps.length
                        ? 'All Milestones Completed'
                        : `Current Focus · Step ${currentStep.order}`}
                    </span>
                    <span className="text-[#787062] dark:text-[#8C8578]">
                      {currentStep.level} · {currentStep.skill} · ~{currentStep.estimatedHours}h
                    </span>
                  </div>
                  <h2 className="font-display text-xl font-bold mt-2 text-[#171512] dark:text-[#F7F4ED]">
                    {currentStep.title}
                  </h2>
                  <p className="mt-2 text-sm leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
                    {currentStep.description}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                  <button
                    type="button"
                    disabled={updatingStepId === currentStep.roadmapId}
                    onClick={() =>
                      void handleStatusChange(
                        currentStep.roadmapId,
                        currentStep.status === 'completed' ? 'pending' : 'completed'
                      )
                    }
                    className="inline-flex items-center gap-2 h-10 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-xs sm:text-sm font-semibold transition-colors cursor-pointer disabled:opacity-60"
                  >
                    {updatingStepId === currentStep.roadmapId ? (
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    )}
                    <span>
                      {currentStep.status === 'completed'
                        ? 'Marked Complete'
                        : 'Mark Current Step Complete'}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate('skills')}
                    className="inline-flex items-center gap-1.5 h-10 px-4 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] text-xs font-semibold hover:border-[#D99B0E] dark:hover:border-[#F5B82E] cursor-pointer"
                  >
                    <span>View Skill Gap Details</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              </div>
            )}
          </section>

          {/* Filter by Job Track if multiple roadmaps exist */}
          {roadmapSteps.some((s) => s.jobId !== roadmapSteps[0]?.jobId) && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setFilterJobId('all')}
                className={`h-8 px-3 rounded-md text-xs font-semibold cursor-pointer ${
                  filterJobId === 'all'
                    ? 'bg-[#F5B82E] text-[#0C0B09]'
                    : 'border border-[#E4DDD0] dark:border-[#29241D]'
                }`}
              >
                All Tracks
              </button>
              {Array.from(new Set(roadmapSteps.map((s) => s.jobId).filter(Boolean))).map((jid) => (
                <button
                  key={jid}
                  type="button"
                  onClick={() => setFilterJobId(jid as number)}
                  className={`h-8 px-3 rounded-md text-xs font-semibold cursor-pointer ${
                    filterJobId === jid
                      ? 'bg-[#F5B82E] text-[#0C0B09]'
                      : 'border border-[#E4DDD0] dark:border-[#29241D]'
                  }`}
                >
                  {jobs.find((j) => j.job_id === jid)?.job_title ?? `Job #${jid}`}
                </button>
              ))}
            </div>
          )}

          {/* Grouped Milestone Steps */}
          <div className="space-y-6">
            {Object.entries(groupedByMilestone).map(([milestone, steps]) => (
              <section
                key={milestone}
                className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 space-y-4"
              >
                <div className="flex items-center justify-between gap-4 pb-3 border-b border-[#E4DDD0] dark:border-[#29241D]">
                  <h2 className="font-display text-base sm:text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
                    {milestone}
                  </h2>
                  <span className="font-mono tabular-nums text-xs text-[#787062] dark:text-[#8C8578]">
                    {steps.filter((s) => s.status === 'completed').length}/{steps.length} done
                  </span>
                </div>

                <div className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
                  {steps.map((step) => {
                    const isDone = step.status === 'completed';
                    const isInProgress = step.status === 'in_progress';
                    const isCurrent = currentStep?.id === step.id && !isDone;
                    const busy = updatingStepId === step.roadmapId;

                    return (
                      <article
                        key={step.id}
                        className="py-5 first:pt-2 last:pb-1 flex flex-col md:flex-row md:items-start justify-between gap-4"
                      >
                        <div className="flex items-start gap-3.5 min-w-0">
                          <span
                            className={`mt-0.5 shrink-0 ${
                              isDone
                                ? 'text-[#15803D] dark:text-[#4ADE80]'
                                : isCurrent || isInProgress
                                  ? 'text-[#8C5E00] dark:text-[#F5B82E]'
                                  : 'text-[#787062]'
                            }`}
                            aria-hidden="true"
                          >
                            {isDone ? (
                              <CheckCircle2 className="h-5 w-5" />
                            ) : (
                              <Circle className="h-5 w-5" />
                            )}
                          </span>

                          <div className="min-w-0 space-y-2">
                            <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-[#787062] dark:text-[#8C8578]">
                              <span className="font-mono tabular-nums font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
                                Step {String(step.order).padStart(2, '0')}
                              </span>
                              <span aria-hidden="true">·</span>
                              <span>{step.skill}</span>
                              {isInProgress && (
                                <>
                                  <span aria-hidden="true">·</span>
                                  <span className="text-[#8C5E00] dark:text-[#F5B82E] font-medium">
                                    In Progress
                                  </span>
                                </>
                              )}
                            </div>

                            <h3
                              className={`font-display text-base font-bold ${
                                isDone
                                  ? 'line-through text-[#787062] dark:text-[#8C8578]'
                                  : 'text-[#171512] dark:text-[#F7F4ED]'
                              }`}
                            >
                              {step.title}
                            </h3>

                            <p className="text-sm text-[#5C5549] dark:text-[#B5AEA1]">
                              {step.description}
                            </p>

                            {step.prerequisites && step.prerequisites.length > 0 && (
                              <p className="text-xs text-[#787062] dark:text-[#8C8578]">
                                Prerequisites: {step.prerequisites.join(', ')}
                              </p>
                            )}

                            {step.resources && step.resources.length > 0 ? (
                              <div className="flex flex-wrap gap-2 pt-1">
                                {step.resources.map((res, rIdx) =>
                                  res.url ? (
                                    <a
                                      key={`${res.title}-${rIdx}`}
                                      href={res.url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#1B1813] text-xs font-medium text-[#8C5E00] dark:text-[#F5B82E] hover:underline"
                                    >
                                      <span>{res.title}</span>
                                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                    </a>
                                  ) : (
                                    <span
                                      key={`${res.title}-${rIdx}`}
                                      className="inline-flex items-center px-2.5 py-1 rounded-md border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#1B1813] text-xs text-[#5C5549] dark:text-[#B5AEA1]"
                                    >
                                      {res.title}
                                    </span>
                                  )
                                )}
                              </div>
                            ) : step.resourceUrl ? (
                              <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                                Resource: {step.resourceUrl}
                              </p>
                            ) : null}
                          </div>
                        </div>

                        <div className="flex items-center md:flex-col md:items-end justify-between gap-2 shrink-0 pl-8 md:pl-0">
                          <span className="inline-flex items-center gap-1 text-xs font-mono tabular-nums text-[#787062] dark:text-[#8C8578]">
                            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>{step.estimatedHours}h</span>
                          </span>

                          <div className="flex items-center gap-2">
                            {!isDone && !isInProgress && (
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => void handleStatusChange(step.roadmapId, 'in_progress')}
                                className="h-9 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] text-xs font-medium hover:border-[#D99B0E] dark:hover:border-[#F5B82E] cursor-pointer disabled:opacity-50"
                              >
                                Start
                              </button>
                            )}
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() =>
                                void handleStatusChange(
                                  step.roadmapId,
                                  isDone ? 'pending' : 'completed'
                                )
                              }
                              aria-label={
                                isDone
                                  ? `Mark ${step.title} as incomplete`
                                  : `Mark ${step.title} as complete`
                              }
                              className={`h-9 px-3.5 rounded-lg text-xs font-semibold transition-colors whitespace-nowrap cursor-pointer disabled:opacity-50 ${
                                isDone
                                  ? 'border border-[#16A34A]/40 bg-[#16A34A]/10 text-[#15803D] dark:text-[#4ADE80]'
                                  : 'border border-[#E4DDD0] dark:border-[#29241D] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] text-[#171512] dark:text-[#F7F4ED]'
                              }`}
                            >
                              {busy ? 'Saving…' : isDone ? 'Completed' : 'Mark Complete'}
                            </button>
                          </div>
                        </div>
                      </article>
                    );
                  })}
                </div>
              </section>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
