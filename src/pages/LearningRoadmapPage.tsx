import { ArrowRight, CheckCircle2, Circle, Clock, MessageSquare } from 'lucide-react';
import { useSkillora } from '../context/SkilloraContext';
import { TARGET_ROLES, type TargetRole } from '../types/skillora';

export function LearningRoadmapPage() {
  const {
    profile,
    setTargetRole,
    roadmapSteps,
    completedStepIds,
    roadmapProgressPct,
    toggleRoadmapStep,
    navigate,
  } = useSkillora();

  const completedCount = roadmapSteps.filter((s) => completedStepIds.includes(s.id)).length;
  const currentStep =
    roadmapSteps.find((s) => !completedStepIds.includes(s.id)) ?? roadmapSteps[0];

  const groupedByMilestone = roadmapSteps.reduce<Record<string, typeof roadmapSteps>>(
    (acc, step) => {
      acc[step.milestone] = acc[step.milestone] ?? [];
      acc[step.milestone].push(step);
      return acc;
    },
    {}
  );

  return (
    <div className="space-y-8">
      {/* Header & Role Selector */}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <div>
          <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
            Personalized Learning Roadmap
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
            {profile.targetRole} Preparation Track
          </h1>
          <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
            Ordered from your highest-priority missing and partially matched skills through
            applied portfolio milestones. Progress saves automatically in your browser.
          </p>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <label htmlFor="roadmap-role-select" className="text-xs font-semibold text-[#5C5549] dark:text-[#B5AEA1]">
            Role:
          </label>
          <select
            id="roadmap-role-select"
            value={profile.targetRole}
            onChange={(e) => setTargetRole(e.target.value as TargetRole)}
            className="h-10 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-sm font-medium text-[#171512] dark:text-[#F7F4ED]"
          >
            {TARGET_ROLES.map((role) => (
              <option key={role} value={role}>
                {role}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Overall Progress & Current Step Spotlight */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 flex flex-col justify-between space-y-5">
          <div>
            <p className="text-xs font-semibold text-[#787062] dark:text-[#8C8578]">
              Completion Progress
            </p>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="font-mono tabular-nums text-4xl font-bold text-[#8C5E00] dark:text-[#F5B82E]">
                {roadmapProgressPct}%
              </span>
              <span className="font-mono tabular-nums text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                {completedCount} / {roadmapSteps.length} steps complete
              </span>
            </div>
            <div
              className="mt-3 h-2.5 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden"
              role="progressbar"
              aria-valuenow={roadmapProgressPct}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="Learning roadmap completion progress"
            >
              <div
                className="h-full bg-[#D99B0E] dark:bg-[#F5B82E] transition-[width] duration-300"
                style={{ width: `${roadmapProgressPct}%` }}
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
                  {completedCount === roadmapSteps.length
                    ? 'All Milestones Completed'
                    : `Current Focus · Step ${currentStep.order}`}
                </span>
                <span className="text-[#787062] dark:text-[#8C8578]">
                  {currentStep.level} · {currentStep.category} · ~{currentStep.estimatedHours}h
                </span>
              </div>
              <h2 className="font-display text-xl font-bold mt-2 text-[#171512] dark:text-[#F7F4ED]">
                {currentStep.title}
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
                {currentStep.description}
              </p>
              <p className="mt-3 text-xs sm:text-sm text-[#171512] dark:text-[#F7F4ED]">
                <strong className="font-semibold">Deliverable:</strong> {currentStep.deliverable}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => toggleRoadmapStep(currentStep.id)}
                className="inline-flex items-center gap-2 h-10 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-xs sm:text-sm font-semibold transition-colors cursor-pointer"
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                <span>
                  {completedStepIds.includes(currentStep.id)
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
                {steps.filter((s) => completedStepIds.includes(s.id)).length}/{steps.length} done
              </span>
            </div>

            <div className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
              {steps.map((step) => {
                const isDone = completedStepIds.includes(step.id);
                const isCurrent = currentStep?.id === step.id && !isDone;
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
                            : isCurrent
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

                      <div className="min-w-0 space-y-1.5">
                        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-[#787062] dark:text-[#8C8578]">
                          <span className="font-mono tabular-nums font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
                            Step 0{step.order}
                          </span>
                          <span aria-hidden="true">·</span>
                          <span>{step.level}</span>
                          <span aria-hidden="true">·</span>
                          <span>{step.category}</span>
                          <span aria-hidden="true">·</span>
                          <span>{step.gapOrigin}</span>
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

                        <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                          <strong className="text-[#171512] dark:text-[#F7F4ED]">
                            Project deliverable:
                          </strong>{' '}
                          {step.deliverable}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center md:flex-col md:items-end justify-between gap-2 shrink-0 pl-8 md:pl-0">
                      <span className="inline-flex items-center gap-1 text-xs font-mono tabular-nums text-[#787062] dark:text-[#8C8578]">
                        <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>{step.estimatedHours}h</span>
                      </span>

                      <button
                        type="button"
                        onClick={() => toggleRoadmapStep(step.id)}
                        aria-label={
                          isDone
                            ? `Mark ${step.title} as incomplete`
                            : `Mark ${step.title} as complete`
                        }
                        className={`h-9 px-3.5 rounded-lg text-xs font-semibold transition-colors whitespace-nowrap cursor-pointer ${
                          isDone
                            ? 'border border-[#16A34A]/40 bg-[#16A34A]/10 text-[#15803D] dark:text-[#4ADE80]'
                            : 'border border-[#E4DDD0] dark:border-[#29241D] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] text-[#171512] dark:text-[#F7F4ED]'
                        }`}
                      >
                        {isDone ? 'Completed' : 'Mark as Complete'}
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
