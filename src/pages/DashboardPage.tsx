import {
  ArrowRight,
  BarChart3,
  BookOpen,
  FileCheck2,
  FileSearch,
  FileWarning,
  Gauge,
  MessageSquare,
  UserCheck,
} from 'lucide-react';
import { RadialScoreGauge } from '../components/RadialScoreGauge';
import { useSkillora } from '../context/SkilloraContext';
import { formatFileSize } from '../utils/careerEngine';

function formatRelativeTime(iso: string): string {
  const diffMs = Date.now() - new Date(iso).getTime();
  const mins = Math.max(1, Math.round(diffMs / 60_000));
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.round(hrs / 24);
  return `${days}d ago`;
}

export function DashboardPage() {
  const {
    profile,
    profileCompletion,
    resume,
    latestAnalysis,
    analyses,
    roadmapSteps,
    completedStepIds,
    roadmapProgressPct,
    interviewEvaluation,
    activities,
    navigate,
    selectAnalysisById,
  } = useSkillora();

  const completedCount = roadmapSteps.filter((s) => completedStepIds.includes(s.id)).length;
  const overallScore = latestAnalysis?.overallReadinessScore ?? Math.round(profileCompletion * 0.6);

  return (
    <div className="space-y-8">
      {/* Welcome Header */}
      <section className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <div>
          <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
            Career Readiness Overview · {profile.targetRole}
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
            Welcome back, {profile.fullName.split(' ')[0]}
          </h1>
          <p className="mt-1 text-sm text-[#5C5549] dark:text-[#B5AEA1]">
            {profile.degree} · {profile.college} · Class of {profile.graduationYear}
          </p>
        </div>

        <button
          type="button"
          onClick={() => navigate('analyze')}
          className="inline-flex items-center justify-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          <FileSearch className="h-4 w-4" aria-hidden="true" />
          <span>Run New Analysis</span>
        </button>
      </section>

      {/* Primary KPI Strip */}
      <section aria-label="Key readiness metrics" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between text-xs text-[#787062] dark:text-[#8C8578]">
            <span>Career Readiness</span>
            <Gauge className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
          </div>
          <p className="mt-3 font-mono tabular-nums text-3xl font-bold text-[#171512] dark:text-[#F7F4ED]">
            {overallScore}%
          </p>
          <button
            type="button"
            onClick={() => navigate('readiness')}
            className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
          >
            <span>Inspect breakdown</span>
            <ArrowRight className="h-3 w-3" aria-hidden="true" />
          </button>
        </div>

        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between text-xs text-[#787062] dark:text-[#8C8578]">
            <span>Profile Completion</span>
            <UserCheck className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
          </div>
          <p className="mt-3 font-mono tabular-nums text-3xl font-bold text-[#171512] dark:text-[#F7F4ED]">
            {profileCompletion}%
          </p>
          <button
            type="button"
            onClick={() => navigate('profile')}
            className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
          >
            <span>{profileCompletion < 100 ? 'Complete profile' : 'Update profile'}</span>
            <ArrowRight className="h-3 w-3" aria-hidden="true" />
          </button>
        </div>

        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between text-xs text-[#787062] dark:text-[#8C8578]">
            <span>Resume Status</span>
            {resume ? (
              <FileCheck2 className="h-4 w-4 text-[#15803D] dark:text-[#4ADE80]" aria-hidden="true" />
            ) : (
              <FileWarning className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
            )}
          </div>
          <div className="mt-3">
            <p className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED] truncate">
              {resume ? 'Uploaded' : 'Not Uploaded'}
            </p>
            <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] truncate mt-0.5">
              {resume ? `${resume.name} · ${formatFileSize(resume.size)}` : 'Upload PDF or DOCX'}
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate('analyze')}
            className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
          >
            <span>{resume ? 'Replace or analyze' : 'Upload resume'}</span>
            <ArrowRight className="h-3 w-3" aria-hidden="true" />
          </button>
        </div>

        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between text-xs text-[#787062] dark:text-[#8C8578]">
            <span>Roadmap Progress</span>
            <BookOpen className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
          </div>
          <div className="mt-3">
            <p className="font-mono tabular-nums text-3xl font-bold text-[#171512] dark:text-[#F7F4ED]">
              {roadmapProgressPct}%
            </p>
            <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5 font-mono tabular-nums">
              {completedCount} of {roadmapSteps.length} steps completed
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate('roadmap')}
            className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
          >
            <span>Continue roadmap</span>
            <ArrowRight className="h-3 w-3" aria-hidden="true" />
          </button>
        </div>
      </section>

      {/* Main 2-Column Overview */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Readiness & Skills Overview */}
        <section className="lg:col-span-7 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
                Readiness & Skills Overview
              </h2>
              <p className="text-xs text-[#787062] dark:text-[#8C8578] mt-0.5">
                {latestAnalysis
                  ? `Latest local demo analysis · ${latestAnalysis.targetRole}`
                  : 'Run an analysis to calculate full role alignment'}
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate('results')}
              className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
            >
              View full results
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-12 gap-6 items-center">
            <div className="sm:col-span-5 flex justify-center">
              <RadialScoreGauge
                score={overallScore}
                label="Overall Readiness"
                sublabel={latestAnalysis?.targetRole ?? profile.targetRole}
              />
            </div>

            <div className="sm:col-span-7 space-y-4">
              {latestAnalysis ? (
                <>
                  <div className="grid grid-cols-3 gap-3 pb-4 border-b border-[#E4DDD0] dark:border-[#29241D] font-mono tabular-nums">
                    <div>
                      <p className="text-xl font-bold text-[#15803D] dark:text-[#4ADE80]">
                        {latestAnalysis.matchedSkills.length}
                      </p>
                      <p className="font-sans text-xs text-[#5C5549] dark:text-[#B5AEA1]">Matched</p>
                    </div>
                    <div>
                      <p className="text-xl font-bold text-[#8C5E00] dark:text-[#F5B82E]">
                        {latestAnalysis.partiallyMatchedSkills.length}
                      </p>
                      <p className="font-sans text-xs text-[#5C5549] dark:text-[#B5AEA1]">Partial</p>
                    </div>
                    <div>
                      <p className="text-xl font-bold text-[#DC2626] dark:text-[#F87171]">
                        {latestAnalysis.missingSkills.length}
                      </p>
                      <p className="font-sans text-xs text-[#5C5549] dark:text-[#B5AEA1]">Missing</p>
                    </div>
                  </div>

                  <div className="space-y-3">
                    {[
                      { label: 'Skill Readiness', value: latestAnalysis.skillReadinessScore },
                      { label: 'Resume Readiness', value: latestAnalysis.resumeReadinessScore },
                      { label: 'JD Match Score', value: latestAnalysis.resumeJobMatchScore },
                    ].map((row) => (
                      <div key={row.label}>
                        <div className="flex justify-between text-xs mb-1">
                          <span className="text-[#5C5549] dark:text-[#B5AEA1]">{row.label}</span>
                          <span className="font-mono tabular-nums font-semibold">{row.value}%</span>
                        </div>
                        <div className="h-1.5 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden">
                          <div
                            className="h-full bg-[#D99B0E] dark:bg-[#F5B82E]"
                            style={{ width: `${row.value}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <p className="text-sm text-[#5C5549] dark:text-[#B5AEA1]">
                  Upload a resume and job description to unlock a role-aligned skill breakdown.
                </p>
              )}
            </div>
          </div>

          {/* Recommended Improvements */}
          {latestAnalysis && (
            <div className="pt-5 border-t border-[#E4DDD0] dark:border-[#29241D]">
              <h3 className="text-xs font-semibold text-[#787062] dark:text-[#8C8578] mb-2.5">
                Recommended Improvements
              </h3>
              <ul className="space-y-2 text-sm text-[#5C5549] dark:text-[#B5AEA1]">
                {latestAnalysis.areasToImprove.slice(0, 3).map((item) => (
                  <li key={item} className="flex items-start gap-2.5">
                    <span className="mt-2 h-1.5 w-1.5 rounded-full bg-[#D99B0E] dark:bg-[#F5B82E] shrink-0" aria-hidden="true" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>

        {/* Recommended Next Steps & Progress Overview */}
        <section className="lg:col-span-5 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 flex flex-col justify-between space-y-6">
          <div className="space-y-5">
            <div>
              <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
                Quick Actions
              </h2>
              <p className="text-xs text-[#787062] dark:text-[#8C8578] mt-0.5">
                Jump directly into any Skillora preparation workflow.
              </p>
            </div>

            <div className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
              {[
                {
                  title: 'Resume & Job Analysis',
                  desc: 'Upload PDF/DOCX resume and compare against a job description.',
                  view: 'analyze' as const,
                  icon: FileSearch,
                },
                {
                  title: 'Detailed Skill Analysis',
                  desc: 'Review proficiency levels, categories, and gap priorities.',
                  view: 'skills' as const,
                  icon: BarChart3,
                },
                {
                  title: 'Learning Roadmap',
                  desc: `${completedCount}/${roadmapSteps.length} milestones marked complete.`,
                  view: 'roadmap' as const,
                  icon: BookOpen,
                },
                {
                  title: 'Interview Practice',
                  desc: interviewEvaluation
                    ? `Last demo score: ${interviewEvaluation.overallScore}% (${interviewEvaluation.role}).`
                    : `Practice 5 role-based ${profile.targetRole} prompts.`,
                  view: 'interview' as const,
                  icon: MessageSquare,
                },
              ].map((action) => {
                const Icon = action.icon;
                return (
                  <button
                    key={action.title}
                    type="button"
                    onClick={() => navigate(action.view)}
                    className="w-full py-3.5 first:pt-1 last:pb-1 flex items-center justify-between gap-4 text-left group cursor-pointer"
                  >
                    <div className="flex items-start gap-3 min-w-0">
                      <Icon
                        className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E] shrink-0 mt-0.5"
                        aria-hidden="true"
                      />
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-[#171512] dark:text-[#F7F4ED] group-hover:text-[#8C5E00] dark:group-hover:text-[#F5B82E] transition-colors">
                          {action.title}
                        </p>
                        <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] truncate mt-0.5">
                          {action.desc}
                        </p>
                      </div>
                    </div>
                    <ArrowRight
                      className="h-4 w-4 text-[#787062] group-hover:text-[#8C5E00] dark:group-hover:text-[#F5B82E] shrink-0 transition-transform group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  </button>
                );
              })}
            </div>
          </div>

          {/* Interview & History Summary */}
          <div className="pt-4 border-t border-[#E4DDD0] dark:border-[#29241D]">
            <p className="text-xs font-semibold text-[#787062] dark:text-[#8C8578] mb-2">
              Recent Analyses ({analyses.length})
            </p>
            <div className="space-y-1.5">
              {analyses.slice(0, 3).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    selectAnalysisById(item.id);
                    navigate('results');
                  }}
                  className="w-full flex items-center justify-between gap-3 py-1.5 text-xs hover:text-[#8C5E00] dark:hover:text-[#F5B82E] transition-colors cursor-pointer"
                >
                  <span className="truncate font-medium">
                    {item.targetRole} · {item.resumeName}
                  </span>
                  <span className="font-mono tabular-nums shrink-0 text-[#8C5E00] dark:text-[#F5B82E] font-semibold">
                    {item.overallReadinessScore}%
                  </span>
                </button>
              ))}
            </div>
          </div>
        </section>
      </div>

      {/* Recent Activities Feed */}
      <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7">
        <div className="flex items-center justify-between gap-4 mb-4">
          <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
            Recent Activities
          </h2>
          <span className="text-xs text-[#787062] dark:text-[#8C8578]">
            Stored locally in demo session
          </span>
        </div>

        <div className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
          {activities.slice(0, 6).map((act) => (
            <div
              key={act.id}
              className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 text-sm"
            >
              <div>
                <span className="font-semibold text-[#171512] dark:text-[#F7F4ED]">
                  {act.title}
                </span>
                <span className="text-[#5C5549] dark:text-[#B5AEA1] sm:ml-2 block sm:inline text-xs sm:text-sm">
                  {act.detail}
                </span>
              </div>
              <span className="font-mono tabular-nums text-xs text-[#787062] dark:text-[#8C8578] shrink-0">
                {formatRelativeTime(act.timestamp)}
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
