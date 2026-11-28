import { useState } from 'react';
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  CheckCircle2,
  FileText,
  MessageSquare,
  Target,
} from 'lucide-react';
import { BrandLogo } from '../components/BrandLogo';
import { ExploreOutlineButton } from '../components/ExploreOutlineButton';
import { GetStartedBannerButton } from '../components/GetStartedBannerButton';
import { JobTitleBanner } from '../components/JobTitleBanner';
import { SkilloraNeoCard } from '../components/SkilloraNeoCard';
import { ThemeToggle } from '../components/ThemeToggle';
import { useSkillora } from '../context/SkilloraContext';
import { ROLE_CATALOG } from '../data/roleCatalog';
import { TARGET_ROLES, type TargetRole } from '../types/skillora';

const HERO_IMAGE = '/src/assets/images/hero_workspace_editorial_1795780492462.jpg';

export function LandingPage() {
  const { auth, navigate, setAuthMode, setTargetRole, continueAsDemoUser, profile } =
    useSkillora();
  const [heroImgFailed, setHeroImgFailed] = useState(false);
  const [selectedPreviewRole, setSelectedPreviewRole] = useState<TargetRole>(profile.targetRole);
  const [launchingDemo, setLaunchingDemo] = useState(false);

  const handlePrimaryCta = () => {
    if (auth?.isAuthenticated) {
      navigate('dashboard');
      return;
    }
    setAuthMode('signup');
    navigate('auth');
  };

  const handleSignInCta = () => {
    if (auth?.isAuthenticated) {
      navigate('dashboard');
      return;
    }
    setAuthMode('signin');
    navigate('auth');
  };

  const handleDemoWorkspace = async (role?: TargetRole) => {
    setLaunchingDemo(true);
    if (role) {
      setTargetRole(role);
    }
    await continueAsDemoUser();
    setLaunchingDemo(false);
  };

  const handleBannerRoleClick = (role: TargetRole) => {
    setSelectedPreviewRole(role);
    setTargetRole(role);
    const el = document.getElementById('roles');
    if (el) {
      el.scrollIntoView({ behavior: 'smooth' });
    }
  };

  const previewCatalog = ROLE_CATALOG[selectedPreviewRole];

  return (
    <div className="min-h-screen bg-[#FAF8F3] dark:bg-[#0C0B09] text-[#171512] dark:text-[#F7F4ED] flex flex-col">
      {/* Top Bar — clean 3-zone contract */}
      <header className="sticky top-0 z-40 border-b border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3]/95 dark:bg-[#0C0B09]/95 backdrop-blur-sm">
        <div className="max-w-[1200px] mx-auto px-4 sm:px-8 h-16 flex items-center justify-between gap-8">
          <BrandLogo onClick={() => navigate('landing')} />

          <nav
            aria-label="Primary navigation"
            className="hidden md:flex items-center gap-7 text-sm font-medium text-[#5C5549] dark:text-[#B5AEA1]"
          >
            <a
              href="#features"
              className="hover:text-[#171512] dark:hover:text-[#F7F4ED] transition-colors whitespace-nowrap shrink-0"
            >
              Features
            </a>
            <a
              href="#how-it-works"
              className="hover:text-[#171512] dark:hover:text-[#F7F4ED] transition-colors whitespace-nowrap shrink-0"
            >
              How It Works
            </a>
            <a
              href="#roles"
              className="hover:text-[#171512] dark:hover:text-[#F7F4ED] transition-colors whitespace-nowrap shrink-0"
            >
              Target Roles
            </a>
            <a
              href="#benefits"
              className="hover:text-[#171512] dark:hover:text-[#F7F4ED] transition-colors whitespace-nowrap shrink-0"
            >
              Benefits
            </a>
          </nav>

          <div className="flex items-center gap-3 shrink-0">
            <ThemeToggle />
            <button
              type="button"
              onClick={handlePrimaryCta}
              className="h-10 px-4 sm:px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold transition-colors duration-150 whitespace-nowrap shrink-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-[#D99B0E] dark:focus-visible:ring-offset-[#0C0B09]"
            >
              {auth?.isAuthenticated ? 'Open Workspace' : 'Get Started'}
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero Section */}
        <section className="max-w-[1200px] mx-auto px-4 sm:px-8 pt-12 pb-14 lg:pt-20 lg:pb-20">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-stretch">
            <div className="lg:col-span-6 flex flex-col justify-center">
              <p className="text-xs font-semibold tracking-wide text-[#8C5E00] dark:text-[#F5B82E] mb-4">
                Career Readiness & Skill Gap Platform
              </p>

              <h1 className="font-display text-[clamp(2.25rem,4vw,3.65rem)] font-bold leading-[1.08] tracking-tight text-[#171512] dark:text-[#F7F4ED] [text-wrap:balance]">
                Know exactly where you stand before you apply.
              </h1>

              <p className="mt-5 text-base sm:text-lg leading-relaxed text-[#5C5549] dark:text-[#B5AEA1] max-w-xl">
                Skillora compares your resume and profile against target job descriptions,
                highlights missing skills, builds a step-by-step learning roadmap, and prepares
                you with role-specific interview practice.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-6">
                <GetStartedBannerButton
                  onClick={handlePrimaryCta}
                  label="GET STARTED"
                />

                <ExploreOutlineButton
                  onClick={() => handleDemoWorkspace()}
                  loading={launchingDemo}
                  label="Explore"
                />
              </div>

              <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-[#787062] dark:text-[#8C8578]">
                <span>8 Technical & Design Roles</span>
                <span aria-hidden="true">·</span>
                <span>PDF & DOCX Resume Support</span>
                <span aria-hidden="true">·</span>
                <button
                  type="button"
                  onClick={handleSignInCta}
                  className="underline underline-offset-4 hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
                >
                  {auth?.isAuthenticated ? `Signed in as ${auth.userName}` : 'Already have a demo account? Sign in'}
                </button>
              </div>
            </div>

            {/* Hero Editorial Media Anchor */}
            <div className="lg:col-span-6 flex flex-col">
              <div className="relative flex-1 min-h-[300px] lg:min-h-[420px] rounded-xl overflow-hidden border border-[#E4DDD0] dark:border-[#29241D] bg-[#14120F]">
                {!heroImgFailed ? (
                  <img
                    src={HERO_IMAGE}
                    alt="Warm minimalist study desk with brass lamp and laptop representing focused career preparation"
                    referrerPolicy="no-referrer"
                    onError={() => setHeroImgFailed(true)}
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <div className="w-full h-full bg-gradient-to-br from-[#1C1812] via-[#13110E] to-[#0C0B09] flex items-center justify-center p-8">
                    <span className="font-display text-xl font-semibold text-[#F5B82E]">
                      Skillora Career Readiness Studio
                    </span>
                  </div>
                )}

                {/* Measured contrast scrim at bottom */}
                <div
                  className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#0C0B09]/90 via-[#0C0B09]/25 to-transparent"
                  aria-hidden="true"
                />

                {/* Grounded summary strip */}
                <div className="absolute inset-x-0 bottom-0 p-5 sm:p-6 text-[#F7F4ED]">
                  <div className="flex flex-wrap items-end justify-between gap-4">
                    <div>
                      <p className="text-xs text-[#F5B82E] font-medium">
                        Sample Readiness Snapshot
                      </p>
                      <p className="font-display text-lg font-semibold mt-0.5">
                        Frontend Developer · Structured Gap Audit
                      </p>
                    </div>
                    <div className="flex items-center gap-5 font-mono tabular-nums text-sm">
                      <div>
                        <span className="block text-[11px] text-[#B5AEA1] font-sans">Readiness</span>
                        <span className="text-lg font-semibold text-[#F5B82E]">76%</span>
                      </div>
                      <div className="h-7 w-px bg-white/15" aria-hidden="true" />
                      <div>
                        <span className="block text-[11px] text-[#B5AEA1] font-sans">Milestones</span>
                        <span className="text-lg font-semibold">3 Stages</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Improved Floating / Rolling Job-Title Banner */}
        <JobTitleBanner
          activeRole={selectedPreviewRole}
          onSelectRole={handleBannerRoleClick}
        />

        {/* Core Capabilities — Asymmetric Bento Layout */}
        <section
          id="features"
          className="max-w-[1200px] mx-auto px-4 sm:px-8 py-16 lg:py-24"
        >
          <div className="max-w-2xl mb-12">
            <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] mb-2.5">
              Core Platform Capabilities
            </p>
            <h2 className="font-display text-2xl sm:text-4xl font-bold tracking-tight text-[#171512] dark:text-[#F7F4ED] [text-wrap:balance]">
              Every stage from resume upload to interview fluency in one workflow.
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {/* Primary wide feature card */}
            <article className="lg:col-span-2 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between gap-4">
                  <FileText className="h-5 w-5 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
                  <span className="text-xs font-mono tabular-nums text-[#787062] dark:text-[#8C8578]">
                    PDF · DOCX · JD Matching
                  </span>
                </div>
                <h3 className="font-display text-xl font-bold mt-5 text-[#171512] dark:text-[#F7F4ED]">
                  Resume & Job Description Readiness Audit
                </h3>
                <p className="mt-2.5 text-sm sm:text-base leading-relaxed text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
                  Upload your resume, paste any target job posting, and pick your target role.
                  Skillora breaks down overall readiness alongside resume-to-role alignment,
                  separating matched skills, partial matches, and high-priority missing gaps.
                </p>
              </div>
              <div className="mt-6 pt-5 border-t border-[#E4DDD0] dark:border-[#29241D] flex flex-wrap items-center justify-between gap-4">
                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                  <span>Skill Readiness</span>
                  <span aria-hidden="true">·</span>
                  <span>Resume Readiness</span>
                  <span aria-hidden="true">·</span>
                  <span>Profile Completeness</span>
                </div>
                <button
                  type="button"
                  onClick={() => handleDemoWorkspace()}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
                >
                  <span>Try analysis flow</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </article>

            {/* Skill Gap Matrix */}
            <article className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 flex flex-col justify-between">
              <div>
                <BarChart3 className="h-5 w-5 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
                <h3 className="font-display text-xl font-bold mt-5 text-[#171512] dark:text-[#F7F4ED]">
                  Clear Skill Gap Analysis
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
                  Inspect proficiency benchmarks by skill category so students and first-time
                  applicants know which fundamentals matter most before submitting applications.
                </p>
              </div>
              <p className="mt-6 pt-4 border-t border-[#E4DDD0] dark:border-[#29241D] text-xs text-[#787062] dark:text-[#8C8578]">
                Matched · Partial · Missing status labels
              </p>
            </article>

            {/* Learning Roadmap */}
            <article className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 flex flex-col justify-between">
              <div>
                <BookOpen className="h-5 w-5 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
                <h3 className="font-display text-xl font-bold mt-5 text-[#171512] dark:text-[#F7F4ED]">
                  Interactive Learning Roadmap
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
                  Turn missing and partially matched skills into ordered Beginner, Intermediate,
                  and Advanced milestones with concrete project deliverables and progress saving.
                </p>
              </div>
              <p className="mt-6 pt-4 border-t border-[#E4DDD0] dark:border-[#29241D] text-xs text-[#787062] dark:text-[#8C8578]">
                Local progress persistence across sessions
              </p>
            </article>

            {/* Interview Practice */}
            <article className="lg:col-span-2 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between gap-4">
                  <MessageSquare className="h-5 w-5 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
                  <span className="text-xs font-mono tabular-nums text-[#787062] dark:text-[#8C8578]">
                    40 Curated Role Prompts
                  </span>
                </div>
                <h3 className="font-display text-xl font-bold mt-5 text-[#171512] dark:text-[#F7F4ED]">
                  Role-Focused Interview Practice
                </h3>
                <p className="mt-2.5 text-sm sm:text-base leading-relaxed text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
                  Practice structured written answers for your chosen target role with retained
                  drafts across questions, instant local rubric feedback on key technical
                  concepts, and clean retry sessions.
                </p>
              </div>
              <div className="mt-6 pt-5 border-t border-[#E4DDD0] dark:border-[#29241D] flex flex-wrap items-center justify-between gap-4">
                <span className="text-xs text-[#787062] dark:text-[#8C8578]">
                  Clearly labeled local rubric scoring — ready for live backend integration
                </span>
                <button
                  type="button"
                  onClick={() => handleDemoWorkspace()}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
                >
                  <span>Preview interview practice</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </article>
          </div>
        </section>

        {/* How It Works — Natural Editorial Numbering */}
        <section
          id="how-it-works"
          className="border-y border-[#E4DDD0] dark:border-[#29241D] bg-[#F3EFE6]/60 dark:bg-[#12100D]"
        >
          <div className="max-w-[1200px] mx-auto px-4 sm:px-8 py-16 lg:py-24">
            <div className="max-w-2xl mb-12">
              <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] mb-2.5">
                How Skillora Works
              </p>
              <h2 className="font-display text-2xl sm:text-4xl font-bold tracking-tight text-[#171512] dark:text-[#F7F4ED] [text-wrap:balance]">
                Four connected steps from profile setup to interview confidence.
              </h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8">
              {[
                {
                  num: '01.',
                  title: 'Build Your Profile',
                  desc: 'Add your degree, graduation year, current technical skills, experience level, and target career role.',
                },
                {
                  num: '02.',
                  title: 'Upload & Compare',
                  desc: 'Attach your PDF or DOCX resume and paste a real job description to evaluate role alignment.',
                },
                {
                  num: '03.',
                  title: 'Audit Skill Gaps',
                  desc: 'Inspect your readiness score, matched strengths, partial matches, and missing competencies.',
                },
                {
                  num: '04.',
                  title: 'Execute & Rehearse',
                  desc: 'Check off ordered roadmap deliverables and practice role-based technical interview prompts.',
                },
              ].map((step) => (
                <div
                  key={step.num}
                  className="pt-5 border-t border-[#D99B0E]/40 dark:border-[#F5B82E]/35"
                >
                  <span className="font-mono tabular-nums text-sm font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
                    {step.num}
                  </span>
                  <h3 className="font-display text-lg font-bold mt-2.5 text-[#171512] dark:text-[#F7F4ED]">
                    {step.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
                    {step.desc}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Interactive Target Role Explorer */}
        <section
          id="roles"
          className="max-w-[1200px] mx-auto px-4 sm:px-8 py-16 lg:py-24"
        >
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
            <div className="lg:col-span-5">
              <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] mb-2.5">
                Role-Specific Benchmarks
              </p>
              <h2 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-[#171512] dark:text-[#F7F4ED] [text-wrap:balance]">
                Tailored to the exact role you are preparing for.
              </h2>
              <p className="mt-3 text-sm sm:text-base leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
                Select any of the eight supported career tracks to inspect the core skills
                Skillora benchmarks across analysis, roadmaps, and interview sessions.
              </p>

              <div className="mt-6 grid grid-cols-2 gap-2.5" role="tablist" aria-label="Preview target roles">
                {TARGET_ROLES.map((role) => {
                  const selected = selectedPreviewRole === role;
                  return (
                    <button
                      key={role}
                      type="button"
                      role="tab"
                      aria-selected={selected}
                      onClick={() => setSelectedPreviewRole(role)}
                      className={`px-3.5 py-2.5 rounded-lg text-left text-xs sm:text-sm font-medium border transition-colors duration-150 cursor-pointer truncate ${
                        selected
                          ? 'bg-[#F5B82E] text-[#0C0B09] border-[#F5B82E] font-semibold'
                          : 'bg-[#FFFFFF] dark:bg-[#14120F] text-[#171512] dark:text-[#F7F4ED] border-[#E4DDD0] dark:border-[#29241D] hover:border-[#D99B0E] dark:hover:border-[#F5B82E]/60'
                      }`}
                    >
                      {role}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="lg:col-span-7 rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8">
              <div className="flex flex-wrap items-center justify-between gap-4 pb-5 border-b border-[#E4DDD0] dark:border-[#29241D]">
                <div>
                  <p className="text-xs text-[#787062] dark:text-[#8C8578]">Selected Track</p>
                  <h3 className="font-display text-2xl font-bold text-[#171512] dark:text-[#F7F4ED] mt-0.5">
                    {previewCatalog.role}
                  </h3>
                </div>
                <Target className="h-5 w-5 text-[#8C5E00] dark:text-[#F5B82E]" aria-hidden="true" />
              </div>

              <p className="mt-4 text-sm leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
                {previewCatalog.summaryTemplate}
              </p>

              <div className="mt-6">
                <p className="text-xs font-semibold text-[#787062] dark:text-[#8C8578] mb-3">
                  Benchmarked Competencies ({previewCatalog.skills.length})
                </p>
                <div className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
                  {previewCatalog.skills.slice(0, 5).map((skill) => (
                    <div
                      key={skill.name}
                      className="py-2.5 flex items-center justify-between gap-4 text-sm"
                    >
                      <div className="min-w-0">
                        <span className="font-medium text-[#171512] dark:text-[#F7F4ED]">
                          {skill.name}
                        </span>
                        <span className="text-xs text-[#787062] dark:text-[#8C8578] ml-2">
                          · {skill.category}
                        </span>
                      </div>
                      <span className="font-mono tabular-nums text-xs font-medium text-[#8C5E00] dark:text-[#F5B82E] shrink-0">
                        Target {skill.targetProficiency}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="mt-6 pt-5 border-t border-[#E4DDD0] dark:border-[#29241D] flex flex-wrap items-center justify-between gap-4">
                <span className="text-xs text-[#787062] dark:text-[#8C8578]">
                  Includes {previewCatalog.interviewQuestions.length} role-specific interview prompts
                </span>
                <button
                  type="button"
                  onClick={() => handleDemoWorkspace(selectedPreviewRole)}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-xs font-semibold transition-colors cursor-pointer whitespace-nowrap"
                >
                  <span>Prepare for {selectedPreviewRole}</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* Benefits & Proof */}
        <section
          id="benefits"
          className="border-t border-[#E4DDD0] dark:border-[#29241D] bg-[#F3EFE6]/60 dark:bg-[#12100D]"
        >
          <div className="max-w-[1200px] mx-auto px-4 sm:px-8 py-16 lg:py-24">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
              <div className="lg:col-span-6">
                <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] mb-2.5">
                  Why Students Choose Skillora
                </p>
                <h2 className="font-display text-2xl sm:text-4xl font-bold tracking-tight text-[#171512] dark:text-[#F7F4ED] [text-wrap:balance]">
                  Replace guesswork with structured, measurable preparation.
                </h2>
                <ul className="mt-6 space-y-4">
                  {[
                    'Honest readiness breakdown across skills, resume keywords, and profile completeness.',
                    'Zero generic fluff — every roadmap step links to a concrete portfolio deliverable.',
                    'Persistent local progress so you can track completed modules and interview answers over time.',
                    'Built with clean Dark and Light modes designed for long study sessions.',
                  ].map((item) => (
                    <li key={item} className="flex items-start gap-3 text-sm sm:text-base text-[#5C5549] dark:text-[#B5AEA1]">
                      <CheckCircle2
                        className="h-5 w-5 text-[#8C5E00] dark:text-[#F5B82E] shrink-0 mt-0.5"
                        aria-hidden="true"
                      />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="lg:col-span-6">
                <SkilloraNeoCard
                  headerTitle="Skillora Readiness Studio"
                  headerMeta="8 Roles · Local Demo"
                >
                  <h3 className="font-display text-xl font-bold text-[#171512] dark:text-[#F7F4ED]">
                    Ready to benchmark your career profile?
                  </h3>
                  <p className="mt-2.5 text-sm leading-relaxed text-[#5C5549] dark:text-[#B5AEA1]">
                    Create a local demo account or step directly into the Skillora workspace to
                    upload a resume, analyze a job description, and generate your roadmap.
                  </p>

                  <div className="mt-6 grid grid-cols-3 gap-4 py-5 border-y border-[#E4DDD0] dark:border-[#29241D] font-mono tabular-nums">
                    <div>
                      <p className="text-2xl font-bold text-[#8C5E00] dark:text-[#F5B82E]">8</p>
                      <p className="font-sans text-xs text-[#787062] dark:text-[#8C8578] mt-1">
                        Target Roles
                      </p>
                    </div>
                    <div>
                      <p className="text-2xl font-bold text-[#8C5E00] dark:text-[#F5B82E]">40</p>
                      <p className="font-sans text-xs text-[#787062] dark:text-[#8C8578] mt-1">
                        Practice Prompts
                      </p>
                    </div>
                    <div>
                      <p className="text-2xl font-bold text-[#8C5E00] dark:text-[#F5B82E]">3</p>
                      <p className="font-sans text-xs text-[#787062] dark:text-[#8C8578] mt-1">
                        Readiness Pillars
                      </p>
                    </div>
                  </div>

                  <div className="mt-6 flex flex-wrap items-center gap-4">
                    <GetStartedBannerButton
                      onClick={handlePrimaryCta}
                      label="GET STARTED"
                    />
                    <button
                      type="button"
                      onClick={handleSignInCta}
                      className="skillora-neo-btn focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-[#D99B0E] dark:focus-visible:ring-[#F5B82E]"
                    >
                      Sign In
                    </button>
                  </div>
                </SkilloraNeoCard>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Quiet Footer */}
      <footer className="border-t border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#0C0B09]">
        <div className="max-w-[1200px] mx-auto px-4 sm:px-8 py-10 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6">
          <div>
            <BrandLogo onClick={() => navigate('landing')} size="sm" />
            <p className="text-xs text-[#787062] dark:text-[#8C8578] mt-2">
              © {new Date().getFullYear()} Skillora. Interactive frontend demo workspace with local storage persistence.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-6 text-xs text-[#5C5549] dark:text-[#B5AEA1]">
            <a href="#features" className="hover:text-[#171512] dark:hover:text-[#F7F4ED]">
              Features
            </a>
            <a href="#how-it-works" className="hover:text-[#171512] dark:hover:text-[#F7F4ED]">
              How It Works
            </a>
            <a href="#roles" className="hover:text-[#171512] dark:hover:text-[#F7F4ED]">
              Target Roles
            </a>
            <button
              type="button"
              onClick={handleSignInCta}
              className="hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
            >
              Sign In
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
