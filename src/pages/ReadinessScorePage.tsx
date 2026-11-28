import { ArrowRight, BookOpen, FileSearch, User } from 'lucide-react';
import { RadialScoreGauge } from '../components/RadialScoreGauge';
import { useSkillora } from '../context/SkilloraContext';

export function ReadinessScorePage() {
  const { latestAnalysis, profile, profileCompletion, resume, navigate } = useSkillora();

  const overallScore = latestAnalysis?.overallReadinessScore ?? Math.round(profileCompletion * 0.6);
  const skillScore = latestAnalysis?.skillReadinessScore ?? 55;
  const resumeScore = latestAnalysis?.resumeReadinessScore ?? (resume ? 72 : 30);
  const profileScore = latestAnalysis?.profileReadinessScore ?? profileCompletion;

  const pillars = [
    {
      title: 'Skill Readiness',
      weight: '50% weight',
      score: skillScore,
      summary: latestAnalysis
        ? `${latestAnalysis.matchedSkills.length} matched, ${latestAnalysis.partiallyMatchedSkills.length} partial, and ${latestAnalysis.missingSkills.length} missing skills for ${latestAnalysis.targetRole}.`
        : 'Add core role skills and run a career analysis to benchmark your stack.',
      actionLabel: 'Open Skill Analysis',
      actionView: 'skills' as const,
    },
    {
      title: 'Resume Readiness',
      weight: '25% weight',
      score: resumeScore,
      summary: resume
        ? `Active resume "${resume.name}" validated (${resume.extension.toUpperCase()}) with keyword alignment checks.`
        : 'No resume uploaded yet. Upload a PDF or DOCX file to increase resume readiness.',
      actionLabel: resume ? 'Re-run Resume Analysis' : 'Upload Resume',
      actionView: 'analyze' as const,
    },
    {
      title: 'Profile Readiness',
      weight: '25% weight',
      score: profileScore,
      summary: `${profileCompletion}% profile fields completed (${profile.skills.length} skills listed for ${profile.targetRole}).`,
      actionLabel: 'Edit Profile',
      actionView: 'profile' as const,
    },
  ];

  return (
    <div className="space-y-8">
      <div className="pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
          Readiness Score Breakdown · {profile.targetRole}
        </p>
        <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
          Career Readiness Score
        </h1>
        <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
          Your overall score combines three weighted pillars: Skill Readiness, Resume Readiness,
          and Profile Completeness.
        </p>
      </div>

      {/* Main Gauge + Pillar Summary */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        <div className="lg:col-span-4 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-8 flex flex-col items-center justify-center text-center">
          <RadialScoreGauge
            score={overallScore}
            label="Overall Readiness Score"
            sublabel={latestAnalysis?.targetRole ?? profile.targetRole}
            size={196}
            strokeWidth={12}
          />
          <p className="mt-5 text-xs leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
            {overallScore >= 80
              ? 'Strong alignment with target role requirements. Focus on interview fluency and quantifying resume impact.'
              : overallScore >= 60
                ? 'Solid foundation established. Closing your top 2–3 skill gaps will meaningfully improve application readiness.'
                : 'Early preparation stage. Complete your profile, upload a tailored resume, and start Milestone 1 of your roadmap.'}
          </p>
        </div>

        <div className="lg:col-span-8 grid grid-cols-1 gap-4">
          {pillars.map((pillar) => (
            <article
              key={pillar.title}
              className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 flex flex-col justify-between gap-4"
            >
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <div>
                  <h2 className="font-display text-base font-bold text-[#171512] dark:text-[#F7F4ED]">
                    {pillar.title}
                  </h2>
                  <span className="text-xs text-[#787062] dark:text-[#8C8578]">{pillar.weight}</span>
                </div>
                <span className="font-mono tabular-nums text-2xl font-bold text-[#8C5E00] dark:text-[#F5B82E]">
                  {pillar.score}%
                </span>
              </div>

              <div className="h-2 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden">
                <div
                  className="h-full bg-[#D99B0E] dark:bg-[#F5B82E] transition-[width] duration-500"
                  style={{ width: `${pillar.score}%` }}
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs sm:text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-xl">
                  {pillar.summary}
                </p>
                <button
                  type="button"
                  onClick={() => navigate(pillar.actionView)}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 whitespace-nowrap cursor-pointer"
                >
                  <span>{pillar.actionLabel}</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </article>
          ))}
        </div>
      </section>

      {/* Areas Requiring Improvement + Recommended Actions */}
      <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-5">
        <div>
          <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
            Areas Requiring Improvement & Recommended Actions
          </h2>
          <p className="text-xs text-[#787062] dark:text-[#8C8578] mt-1">
            Concrete steps prioritized to lift your readiness score fastest.
          </p>
        </div>

        <ul className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
          {(latestAnalysis?.areasToImprove ?? [
            'Upload a current resume and run an analysis against a real job description.',
            'Add at least 5 technical or domain skills in your profile.',
          ]).map((item, idx) => (
            <li key={item} className="py-3.5 flex items-start gap-3 text-sm text-[#5C5549] dark:text-[#B5AEA1]">
              <span className="font-mono tabular-nums text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] mt-0.5 shrink-0">
                0{idx + 1}.
              </span>
              <span>{item}</span>
            </li>
          ))}
        </ul>

        <div className="pt-3 flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => navigate('roadmap')}
            className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold cursor-pointer"
          >
            <BookOpen className="h-4 w-4" aria-hidden="true" />
            <span>Follow Learning Roadmap</span>
          </button>
          <button
            type="button"
            onClick={() => navigate('analyze')}
            className="inline-flex items-center gap-2 h-11 px-5 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] text-sm font-semibold cursor-pointer"
          >
            <FileSearch className="h-4 w-4" aria-hidden="true" />
            <span>Update Resume & JD</span>
          </button>
          <button
            type="button"
            onClick={() => navigate('profile')}
            className="inline-flex items-center gap-2 h-11 px-5 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] text-sm font-medium cursor-pointer"
          >
            <User className="h-4 w-4" aria-hidden="true" />
            <span>Refine Profile</span>
          </button>
        </div>
      </section>
    </div>
  );
}
