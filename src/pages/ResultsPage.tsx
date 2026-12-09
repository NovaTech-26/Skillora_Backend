import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  BookOpen,
  CheckCircle2,
  FileSearch,
  Info,
  LayoutDashboard,
  MessageSquare,
  XCircle,
} from 'lucide-react';
import { RadialScoreGauge } from '../components/RadialScoreGauge';
import { useSkillora } from '../context/SkilloraContext';

export function ResultsPage() {
  const { analyses, latestAnalysis, selectAnalysisById, navigate } = useSkillora();

  if (!latestAnalysis) {
    return (
      <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-10 text-center space-y-4">
        <h1 className="font-display text-2xl font-bold text-[#171512] dark:text-[#F7F4ED]">
          No analysis results yet
        </h1>
        <p className="text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-md mx-auto">
          Upload a resume, select a job role, and run an AI analysis to generate your Skillora
          readiness report.
        </p>
        <button
          type="button"
          onClick={() => navigate('analyze')}
          className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold cursor-pointer"
        >
          <span>Start New Analysis</span>
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Header & History Switcher */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <div>
          <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
            AI Analysis Report · {latestAnalysis.targetRole}
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
            Career Readiness Results
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-[#5C5549] dark:text-[#B5AEA1]">
            Resume: {latestAnalysis.resumeName}
            {latestAnalysis.createdAt
              ? ` · Analyzed ${new Date(latestAnalysis.createdAt).toLocaleString()}`
              : ''}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          {analyses.length > 1 && (
            <select
              aria-label="Select saved analysis"
              value={latestAnalysis.id}
              onChange={(e) => void selectAnalysisById(e.target.value)}
              className="h-10 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-xs font-medium text-[#171512] dark:text-[#F7F4ED]"
            >
              {analyses.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.targetRole} · {a.resumeName} ({a.overallReadinessScore}%)
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={() => navigate('analyze')}
            className="inline-flex items-center justify-center gap-2 h-10 px-4 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] text-xs font-semibold cursor-pointer whitespace-nowrap shrink-0"
          >
            <FileSearch className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
            <span>Analyze Another Job</span>
          </button>
        </div>
      </div>

      {/* AI Methodology / Disclaimer */}
      <div className="rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] px-4 py-3 flex items-start gap-2.5 text-xs text-[#5C5549] dark:text-[#B5AEA1]">
        <Info className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E] shrink-0 mt-0.5" aria-hidden="true" />
        <span>
          {latestAnalysis.disclaimer ||
            'Evaluated using Skillora Cloud AI extraction and deterministic evidence-based skill matching. Scores are persisted in your Skillora account.'}
        </span>
      </div>

      {/* Top Score & Summary Panel */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 flex flex-col sm:flex-row lg:flex-col xl:flex-row items-center justify-around gap-6">
          <RadialScoreGauge
            score={latestAnalysis.overallReadinessScore}
            label="Overall Readiness"
            sublabel="Career Readiness Score"
            size={158}
          />
          <RadialScoreGauge
            score={latestAnalysis.resumeJobMatchScore}
            label="Skill Match"
            sublabel={latestAnalysis.targetRole}
            size={158}
          />
        </div>

        <div className="lg:col-span-7 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-7 flex flex-col justify-between space-y-5">
          <div>
            <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
              AI Assessment Summary
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
              {latestAnalysis.roleSummary}
            </p>
          </div>

          {/* Category Visualization */}
          <div className="space-y-3 pt-4 border-t border-[#E4DDD0] dark:border-[#29241D]">
            <p className="text-xs font-semibold text-[#787062] dark:text-[#8C8578]">
              Category Alignment Breakdown
            </p>
            {latestAnalysis.categoryBreakdown.length > 0 ? (
              latestAnalysis.categoryBreakdown.map((cat) => (
                <div key={cat.category}>
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="font-medium text-[#171512] dark:text-[#F7F4ED]">
                      {cat.category}
                    </span>
                    <span className="font-mono tabular-nums text-[#5C5549] dark:text-[#B5AEA1]">
                      {cat.totalCount === 100
                        ? `${cat.score}%`
                        : `${cat.matchedCount}/${cat.totalCount} matched · ${cat.score}%`}
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden">
                    <div
                      className="h-full bg-[#D99B0E] dark:bg-[#F5B82E] transition-[width] duration-500"
                      style={{ width: `${cat.score}%` }}
                    />
                  </div>
                </div>
              ))
            ) : (
              <p className="text-xs text-[#787062]">
                Detailed category breakdown is available on the Readiness Score page.
              </p>
            )}
          </div>
        </div>
      </section>

      {/* Matched / Partial / Missing Skills Matrix */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-base font-bold text-[#171512] dark:text-[#F7F4ED] flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-[#15803D] dark:text-[#4ADE80]" aria-hidden="true" />
              <span>Matched Skills</span>
            </h2>
            <span className="font-mono tabular-nums text-xs font-semibold text-[#15803D] dark:text-[#4ADE80]">
              {latestAnalysis.matchedSkills.length}
            </span>
          </div>
          <ul className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
            {latestAnalysis.matchedSkills.map((skill) => (
              <li key={skill.name} className="py-2.5 flex items-center justify-between gap-3 text-sm">
                <span className="font-medium text-[#171512] dark:text-[#F7F4ED]">{skill.name}</span>
                <span className="text-xs text-[#15803D] dark:text-[#4ADE80]">{skill.priority}</span>
              </li>
            ))}
            {latestAnalysis.matchedSkills.length === 0 && (
              <li className="py-2 text-xs text-[#787062]">No direct matches detected yet.</li>
            )}
          </ul>
        </div>

        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-base font-bold text-[#171512] dark:text-[#F7F4ED] flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
              <span>Partially Matched</span>
            </h2>
            <span className="font-mono tabular-nums text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
              {latestAnalysis.partiallyMatchedSkills.length}
            </span>
          </div>
          <ul className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
            {latestAnalysis.partiallyMatchedSkills.map((skill) => (
              <li key={skill.name} className="py-2.5 flex items-center justify-between gap-3 text-sm">
                <span className="font-medium text-[#171512] dark:text-[#F7F4ED]">{skill.name}</span>
                <span className="text-xs text-[#8C5E00] dark:text-[#F5B82E]">{skill.priority}</span>
              </li>
            ))}
            {latestAnalysis.partiallyMatchedSkills.length === 0 && (
              <li className="py-2 text-xs text-[#787062]">No partially matched skills flagged.</li>
            )}
          </ul>
        </div>

        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-base font-bold text-[#171512] dark:text-[#F7F4ED] flex items-center gap-2">
              <XCircle className="h-4 w-4 text-[#DC2626] dark:text-[#F87171]" aria-hidden="true" />
              <span>Missing Skills</span>
            </h2>
            <span className="font-mono tabular-nums text-xs font-semibold text-[#DC2626] dark:text-[#F87171]">
              {latestAnalysis.missingSkills.length}
            </span>
          </div>
          <ul className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
            {latestAnalysis.missingSkills.map((skill) => (
              <li key={skill.name} className="py-2.5 flex items-center justify-between gap-3 text-sm">
                <span className="font-medium text-[#171512] dark:text-[#F7F4ED]">{skill.name}</span>
                <span className="text-xs text-[#DC2626] dark:text-[#F87171]">{skill.priority}</span>
              </li>
            ))}
            {latestAnalysis.missingSkills.length === 0 && (
              <li className="py-2 text-xs text-[#15803D] dark:text-[#4ADE80]">
                All benchmarked role skills accounted for.
              </li>
            )}
          </ul>
        </div>
      </section>

      {/* Areas to Improve & Recommendations */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 space-y-3">
          <h2 className="font-display text-base font-bold text-[#171512] dark:text-[#F7F4ED]">
            Areas to Improve
          </h2>
          {latestAnalysis.areasToImprove.length > 0 ? (
            <ul className="space-y-2.5 text-sm text-[#5C5549] dark:text-[#B5AEA1]">
              {latestAnalysis.areasToImprove.map((area) => (
                <li key={area} className="flex items-start gap-2.5">
                  <span className="mt-2 h-1.5 w-1.5 rounded-full bg-[#D99B0E] dark:bg-[#F5B82E] shrink-0" aria-hidden="true" />
                  <span>{area}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-[#787062]">No critical weaknesses flagged in this analysis.</p>
          )}
        </div>

        <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 space-y-3">
          <h2 className="font-display text-base font-bold text-[#171512] dark:text-[#F7F4ED]">
            Recommendations
          </h2>
          {latestAnalysis.recommendedNextSteps.length > 0 ? (
            <ol className="space-y-2.5 text-sm text-[#5C5549] dark:text-[#B5AEA1]">
              {latestAnalysis.recommendedNextSteps.map((step, idx) => (
                <li key={step} className="flex items-start gap-2.5">
                  <span className="font-mono tabular-nums text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] mt-0.5 shrink-0">
                    0{idx + 1}.
                  </span>
                  <span>{step}</span>
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-sm text-[#787062]">Proceed to Learning Roadmap or Interview Practice.</p>
          )}
        </div>
      </section>

      {/* Navigation Actions */}
      <section
        aria-label="Next actions from analysis results"
        className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 flex flex-wrap items-center gap-3"
      >
        <button
          type="button"
          onClick={() => navigate('roadmap')}
          className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold transition-colors cursor-pointer"
        >
          <BookOpen className="h-4 w-4" aria-hidden="true" />
          <span>Build Learning Roadmap</span>
        </button>

        <button
          type="button"
          onClick={() => navigate('skills')}
          className="inline-flex items-center gap-2 h-11 px-4 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] text-sm font-semibold transition-colors cursor-pointer"
        >
          <BarChart3 className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
          <span>View Skill Analysis</span>
        </button>

        <button
          type="button"
          onClick={() => navigate('interview')}
          className="inline-flex items-center gap-2 h-11 px-4 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] text-sm font-semibold transition-colors cursor-pointer"
        >
          <MessageSquare className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
          <span>Start Interview Practice</span>
        </button>

        <button
          type="button"
          onClick={() => navigate('analyze')}
          className="inline-flex items-center gap-2 h-11 px-4 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] text-sm font-medium transition-colors cursor-pointer"
        >
          <FileSearch className="h-4 w-4" aria-hidden="true" />
          <span>Analyze Another Job</span>
        </button>

        <button
          type="button"
          onClick={() => navigate('dashboard')}
          className="inline-flex items-center gap-2 h-11 px-4 rounded-lg text-sm font-medium text-[#5C5549] dark:text-[#B5AEA1] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
        >
          <LayoutDashboard className="h-4 w-4" aria-hidden="true" />
          <span>Return to Dashboard</span>
        </button>
      </section>
    </div>
  );
}
