import { useMemo, useState } from 'react';
import { AlertTriangle, ArrowRight, BookOpen, CheckCircle2, XCircle } from 'lucide-react';
import { useSkillora } from '../context/SkilloraContext';
import type { SkillEvaluation, SkillMatchStatus } from '../types/skillora';

type SkillFilter = 'all' | SkillMatchStatus;

export function SkillAnalysisPage() {
  const { latestAnalysis, navigate } = useSkillora();
  const [filter, setFilter] = useState<SkillFilter>('all');

  const allSkills: SkillEvaluation[] = useMemo(() => {
    if (!latestAnalysis) return [];
    return [
      ...latestAnalysis.missingSkills,
      ...latestAnalysis.partiallyMatchedSkills,
      ...latestAnalysis.matchedSkills,
    ];
  }, [latestAnalysis]);

  const filteredSkills = useMemo(() => {
    if (filter === 'all') return allSkills;
    return allSkills.filter((s) => s.status === filter);
  }, [allSkills, filter]);

  if (!latestAnalysis) {
    return (
      <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-10 text-center space-y-4">
        <h1 className="font-display text-2xl font-bold">No skill analysis available yet</h1>
        <p className="text-sm text-[#5C5549] dark:text-[#B5AEA1]">
          Run a career analysis first to see your matched, partial, and missing skills.
        </p>
        <button
          type="button"
          onClick={() => navigate('analyze')}
          className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold cursor-pointer"
        >
          <span>Run Analysis</span>
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    );
  }

  const filterTabs: { id: SkillFilter; label: string; count: number }[] = [
    { id: 'all', label: 'All Skills', count: allSkills.length },
    { id: 'matched', label: 'Matched', count: latestAnalysis.matchedSkills.length },
    { id: 'partial', label: 'Partial', count: latestAnalysis.partiallyMatchedSkills.length },
    { id: 'missing', label: 'Missing', count: latestAnalysis.missingSkills.length },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <div>
          <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
            Skill Gap Matrix · {latestAnalysis.targetRole}
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
            Detailed Skill Analysis
          </h1>
          <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
            Compare your current estimated proficiency against {latestAnalysis.targetRole}{' '}
            benchmarks and inspect focused recommendations for each gap.
          </p>
        </div>

        <button
          type="button"
          onClick={() => navigate('roadmap')}
          className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold whitespace-nowrap shrink-0 cursor-pointer"
        >
          <BookOpen className="h-4 w-4" aria-hidden="true" />
          <span>Open Learning Roadmap</span>
        </button>
      </div>

      {/* Category Readiness Overview */}
      <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
            Skill Categories
          </h2>
          <span className="text-xs text-[#787062] dark:text-[#8C8578]">
            Overall Skill Readiness:{' '}
            <strong className="font-mono tabular-nums text-[#8C5E00] dark:text-[#F5B82E]">
              {latestAnalysis.skillReadinessScore}%
            </strong>
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {latestAnalysis.categoryBreakdown.map((cat) => (
            <div
              key={cat.category}
              className="pt-3 border-t border-[#E4DDD0] dark:border-[#29241D] space-y-2"
            >
              <div className="flex items-baseline justify-between gap-2">
                <p className="text-sm font-semibold text-[#171512] dark:text-[#F7F4ED]">
                  {cat.category}
                </p>
                <span className="font-mono tabular-nums text-sm font-bold text-[#8C5E00] dark:text-[#F5B82E]">
                  {cat.score}%
                </span>
              </div>
              <div className="h-2 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden">
                <div
                  className="h-full bg-[#D99B0E] dark:bg-[#F5B82E]"
                  style={{ width: `${cat.score}%` }}
                />
              </div>
              <p className="text-xs text-[#787062] dark:text-[#8C8578] font-mono tabular-nums">
                {cat.matchedCount} of {cat.totalCount} skills matched
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Filter Bar + Proficiency Gap Rows */}
      <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
            Skill Proficiency & Gap Details
          </h2>

          <div
            className="inline-flex flex-wrap items-center gap-1 p-1 rounded-lg bg-[#F3EFE6] dark:bg-[#1B1813]"
            role="tablist"
            aria-label="Filter skills by match status"
          >
            {filterTabs.map((tab) => {
              const active = filter === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setFilter(tab.id)}
                  className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-colors whitespace-nowrap cursor-pointer ${
                    active
                      ? 'bg-[#FFFFFF] dark:bg-[#14120F] text-[#171512] dark:text-[#F7F4ED] shadow-xs'
                      : 'text-[#5C5549] dark:text-[#B5AEA1] hover:text-[#171512] dark:hover:text-[#F7F4ED]'
                  }`}
                >
                  {tab.label} ({tab.count})
                </button>
              );
            })}
          </div>
        </div>

        <div className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
          {filteredSkills.map((skill) => {
            const gap = Math.max(0, skill.targetProficiency - skill.currentProficiency);
            const statusMeta =
              skill.status === 'matched'
                ? {
                    label: 'Matched',
                    color: 'text-[#15803D] dark:text-[#4ADE80]',
                    bar: 'bg-[#16A34A]',
                    Icon: CheckCircle2,
                  }
                : skill.status === 'partial'
                  ? {
                      label: 'Partially Matched',
                      color: 'text-[#8C5E00] dark:text-[#F5B82E]',
                      bar: 'bg-[#D99B0E] dark:bg-[#F5B82E]',
                      Icon: AlertTriangle,
                    }
                  : {
                      label: 'Missing Skill',
                      color: 'text-[#DC2626] dark:text-[#F87171]',
                      bar: 'bg-[#DC2626]',
                      Icon: XCircle,
                    };

            const StatusIcon = statusMeta.Icon;

            return (
              <article key={skill.name} className="py-5 first:pt-1 last:pb-1 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h3 className="font-display text-base font-bold text-[#171512] dark:text-[#F7F4ED]">
                      {skill.name}
                    </h3>
                    <p className="text-xs text-[#787062] dark:text-[#8C8578] mt-0.5">
                      {skill.category} · Priority: {skill.priority}
                    </p>
                  </div>

                  <div className="flex items-center gap-4 text-xs">
                    <span className={`inline-flex items-center gap-1.5 font-semibold ${statusMeta.color}`}>
                      <StatusIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>{statusMeta.label}</span>
                    </span>
                    <span className="font-mono tabular-nums text-[#5C5549] dark:text-[#B5AEA1]">
                      Current {skill.currentProficiency}% / Target {skill.targetProficiency}%
                    </span>
                  </div>
                </div>

                {/* Proficiency visual bar with target marker */}
                <div className="relative h-2.5 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden">
                  <div
                    className={`h-full rounded-full ${statusMeta.bar} transition-[width] duration-500`}
                    style={{ width: `${skill.currentProficiency}%` }}
                  />
                  <div
                    className="absolute top-0 bottom-0 w-0.5 bg-[#171512]/50 dark:bg-[#F7F4ED]/60"
                    style={{ left: `${skill.targetProficiency}%` }}
                    title={`Target benchmark: ${skill.targetProficiency}%`}
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 text-xs sm:text-sm text-[#5C5549] dark:text-[#B5AEA1]">
                  <p>
                    {skill.recommendation}
                    {skill.evidence ? (
                      <span className="block mt-1 text-xs text-[#787062] dark:text-[#8C8578]">
                        Evidence: &ldquo;{skill.evidence}&rdquo;
                      </span>
                    ) : null}
                  </p>
                  {gap > 0 && (
                    <span className="font-mono tabular-nums text-xs text-[#8C5E00] dark:text-[#F5B82E] shrink-0">
                      Gap: −{gap}%
                    </span>
                  )}
                </div>
              </article>
            );
          })}

          {filteredSkills.length === 0 && (
            <p className="py-8 text-center text-sm text-[#787062]">
              No skills fall under this filter category.
            </p>
          )}
        </div>
      </section>
    </div>
  );
}
