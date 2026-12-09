import React, { useEffect, useMemo, useState } from 'react';
import { AlertCircle, ArrowRight, CheckCircle2, Loader2, Plus, X } from 'lucide-react';
import { useSkillora } from '../context/SkilloraContext';
import { ROLE_CATALOG } from '../data/roleCatalog';
import {
  TARGET_ROLES,
  type ExperienceLevel,
  type TargetRole,
  type UserProfile,
  type ValidationErrors,
} from '../types/skillora';
import { calculateProfileCompletion, validateProfileInput } from '../utils/careerEngine';

const EXPERIENCE_LEVELS: ExperienceLevel[] = [
  'Student / Fresher',
  'Internship Experience',
  'Junior (0–2 years)',
  'Mid-Level (2–5 years)',
];

export function ProfilePage({ isOnboarding = false }: { isOnboarding?: boolean }) {
  const { profile, updateProfile, navigate } = useSkillora();

  const [form, setForm] = useState<UserProfile>(profile);
  const [skillInput, setSkillInput] = useState('');
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [savedBanner, setSavedBanner] = useState(false);

  useEffect(() => {
    setForm(profile);
  }, [profile]);

  const completionPct = useMemo(() => calculateProfileCompletion(form), [form]);

  const suggestedSkills = useMemo(() => {
    const roleSkills = ROLE_CATALOG[form.targetRole].skills.map((s) => s.name);
    const existingLower = new Set(form.skills.map((s) => s.toLowerCase()));
    return roleSkills.filter((s) => !existingLower.has(s.toLowerCase())).slice(0, 5);
  }, [form.skills, form.targetRole]);

  const addSkill = (raw: string) => {
    const cleaned = raw.trim();
    if (!cleaned) return;
    const exists = form.skills.some((s) => s.toLowerCase() === cleaned.toLowerCase());
    if (!exists) {
      setForm((prev) => ({ ...prev, skills: [...prev.skills, cleaned] }));
    }
    setSkillInput('');
    setErrors((prev) => ({ ...prev, skills: undefined }));
    setSavedBanner(false);
  };

  const removeSkill = (skill: string) => {
    setForm((prev) => ({
      ...prev,
      skills: prev.skills.filter((s) => s !== skill),
    }));
    setSavedBanner(false);
  };

  const handleFieldChange = <K extends keyof UserProfile>(key: K, value: UserProfile[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
    setSavedBanner(false);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(null);
    const validationErrors = validateProfileInput(form);
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) return;

    try {
      setSaving(true);
      await updateProfile(form);
      setSavedBanner(true);
      if (isOnboarding) {
        navigate('dashboard');
      }
    } catch (err) {
      setSavedBanner(false);
      setSaveError(err instanceof Error ? err.message : 'Unable to save profile changes.');
    } finally {
      setSaving(false);
    }
  };

  const fieldClass = (hasError?: boolean) =>
    `w-full h-11 px-3.5 rounded-lg border text-sm bg-[#FAF8F3] dark:bg-[#0C0B09] text-[#171512] dark:text-[#F7F4ED] placeholder:text-[#787062] focus:outline-none focus:ring-2 transition-colors ${
      hasError
        ? 'border-[#DC2626] focus:ring-[#DC2626]/30'
        : 'border-[#E4DDD0] dark:border-[#29241D] focus:border-[#D99B0E] dark:focus:border-[#F5B82E] focus:ring-[#F5B82E]/25'
    }`;

  return (
    <div className="space-y-8">
      {/* Header & Completion Bar */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <div>
          <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
            {isOnboarding ? 'Step 1 · Profile Onboarding' : 'Profile & Career Preferences'}
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
            {isOnboarding ? 'Complete your career profile' : 'Edit your Skillora profile'}
          </h1>
          <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
            Your skills, academic background, and target role directly inform your readiness
            score, skill gap matrix, learning roadmap, and interview questions.
          </p>
        </div>

        <div className="w-full md:w-64 shrink-0">
          <div className="flex items-center justify-between text-xs mb-1.5">
            <span className="font-medium text-[#5C5549] dark:text-[#B5AEA1]">
              Profile Completion
            </span>
            <span className="font-mono tabular-nums font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
              {completionPct}%
            </span>
          </div>
          <div
            className="h-2 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden"
            role="progressbar"
            aria-valuenow={completionPct}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Profile completion percentage"
          >
            <div
              className="h-full bg-[#D99B0E] dark:bg-[#F5B82E] transition-[width] duration-300"
              style={{ width: `${completionPct}%` }}
            />
          </div>
        </div>
      </div>

      {saveError && (
        <div
          role="alert"
          className="rounded-lg border border-[#DC2626]/40 bg-[#DC2626]/10 px-4 py-3 flex items-center gap-2.5 text-sm text-[#DC2626] dark:text-[#F87171]"
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{saveError}</span>
        </div>
      )}

      {savedBanner && !saveError && (
        <div
          role="status"
          className="rounded-lg border border-[#16A34A]/40 bg-[#16A34A]/10 px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-sm text-[#15803D] dark:text-[#4ADE80]"
        >
          <span className="inline-flex items-center gap-2 font-medium">
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            Profile saved to your Skillora account.
          </span>
          <button
            type="button"
            onClick={() => navigate('dashboard')}
            className="text-xs font-semibold underline underline-offset-4 cursor-pointer"
          >
            Go to Dashboard
          </button>
        </div>
      )}

      <form onSubmit={handleSave} noValidate className="space-y-8">
        {/* Personal & Academic Details */}
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-6">
          <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
            Personal & Academic Information
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <label htmlFor="profile-name" className="block text-xs font-semibold mb-1.5">
                Full Name
              </label>
              <input
                id="profile-name"
                type="text"
                readOnly
                value={form.fullName}
                placeholder="Your full name"
                className={`${fieldClass(Boolean(errors.fullName))} opacity-80 cursor-not-allowed`}
              />
              {errors.fullName && (
                <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                  {errors.fullName}
                </p>
              )}
            </div>

            <div>
              <label htmlFor="profile-email" className="block text-xs font-semibold mb-1.5">
                Email Address
              </label>
              <input
                id="profile-email"
                type="email"
                readOnly
                value={form.email}
                placeholder="you@university.edu"
                className={`${fieldClass(Boolean(errors.email))} opacity-80 cursor-not-allowed`}
              />
              {errors.email && (
                <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                  {errors.email}
                </p>
              )}
            </div>

            <div>
              <label htmlFor="profile-college" className="block text-xs font-semibold mb-1.5">
                College / University
              </label>
              <input
                id="profile-college"
                type="text"
                value={form.college}
                onChange={(e) => handleFieldChange('college', e.target.value)}
                placeholder="e.g. National Institute of Technology"
                className={fieldClass(Boolean(errors.college))}
              />
              {errors.college && (
                <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                  {errors.college}
                </p>
              )}
            </div>

            <div>
              <label htmlFor="profile-branch" className="block text-xs font-semibold mb-1.5">
                Branch / Specialization
              </label>
              <input
                id="profile-branch"
                type="text"
                value={form.branch ?? ''}
                onChange={(e) => handleFieldChange('branch', e.target.value)}
                placeholder="e.g. Computer Science & Engineering"
                className={fieldClass(false)}
              />
            </div>

            <div className="md:col-span-2 grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="sm:col-span-2">
                <label htmlFor="profile-degree" className="block text-xs font-semibold mb-1.5">
                  Degree / Program
                </label>
                <input
                  id="profile-degree"
                  type="text"
                  value={form.degree}
                  onChange={(e) => handleFieldChange('degree', e.target.value)}
                  placeholder="e.g. B.Tech in Computer Science"
                  className={fieldClass(Boolean(errors.degree))}
                />
                {errors.degree && (
                  <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                    {errors.degree}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="profile-grad" className="block text-xs font-semibold mb-1.5">
                  Graduation Year
                </label>
                <input
                  id="profile-grad"
                  type="text"
                  inputMode="numeric"
                  maxLength={4}
                  value={form.graduationYear}
                  onChange={(e) => handleFieldChange('graduationYear', e.target.value)}
                  placeholder="2026"
                  className={`${fieldClass(Boolean(errors.graduationYear))} font-mono tabular-nums`}
                />
                {errors.graduationYear && (
                  <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                    {errors.graduationYear}
                  </p>
                )}
              </div>
            </div>
          </div>
        </section>

        {/* Target Role & Experience */}
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-6">
          <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
            Target Career Role & Experience
          </h2>

          <div>
            <p className="text-xs font-semibold mb-2.5 text-[#171512] dark:text-[#F7F4ED]">
              Target Job Role
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              {TARGET_ROLES.map((role: TargetRole) => {
                const active = form.targetRole === role;
                return (
                  <button
                    key={role}
                    type="button"
                    onClick={() => handleFieldChange('targetRole', role)}
                    aria-pressed={active}
                    className={`px-3 py-2.5 rounded-lg border text-xs sm:text-sm font-medium text-left transition-colors cursor-pointer truncate ${
                      active
                        ? 'bg-[#F5B82E] border-[#F5B82E] text-[#0C0B09] font-semibold'
                        : 'bg-[#FAF8F3] dark:bg-[#0C0B09] border-[#E4DDD0] dark:border-[#29241D] text-[#171512] dark:text-[#F7F4ED] hover:border-[#D99B0E] dark:hover:border-[#F5B82E]/60'
                    }`}
                  >
                    {role}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <label htmlFor="profile-experience" className="block text-xs font-semibold mb-1.5">
                Experience Level
              </label>
              <select
                id="profile-experience"
                value={form.experienceLevel}
                onChange={(e) =>
                  handleFieldChange('experienceLevel', e.target.value as ExperienceLevel)
                }
                className={fieldClass(false)}
              >
                {EXPERIENCE_LEVELS.map((lvl) => (
                  <option key={lvl} value={lvl}>
                    {lvl}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="profile-interest" className="block text-xs font-semibold mb-1.5">
                Career Interest
              </label>
              <input
                id="profile-interest"
                type="text"
                value={form.careerInterest}
                onChange={(e) => handleFieldChange('careerInterest', e.target.value)}
                placeholder="What kind of products or engineering problems excite you?"
                className={fieldClass(Boolean(errors.careerInterest))}
              />
              {errors.careerInterest && (
                <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                  {errors.careerInterest}
                </p>
              )}
            </div>
          </div>
        </section>

        {/* Skills Inventory */}
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-5">
          <div>
            <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
              Current Skills
            </h2>
            <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-1">
              Add languages, frameworks, tools, or design methods you already use.
            </p>
          </div>

          <div className="flex flex-col sm:flex-row gap-3">
            <label htmlFor="profile-add-skill" className="sr-only">
              Add a skill
            </label>
            <input
              id="profile-add-skill"
              type="text"
              value={skillInput}
              onChange={(e) => setSkillInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  addSkill(skillInput);
                }
              }}
              placeholder="Type a skill (e.g. TypeScript, SQL, Figma) and press Add"
              className={fieldClass(Boolean(errors.skills))}
            />
            <button
              type="button"
              onClick={() => addSkill(skillInput)}
              className="inline-flex items-center justify-center gap-1.5 h-11 px-5 rounded-lg border border-[#D99B0E] dark:border-[#F5B82E] text-[#8C5E00] dark:text-[#F5B82E] hover:bg-[#F5B82E]/10 text-sm font-semibold whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Add Skill</span>
            </button>
          </div>

          {errors.skills && (
            <p role="alert" className="text-xs text-[#DC2626] dark:text-[#F87171]">
              {errors.skills}
            </p>
          )}

          {/* Interactive removable skill buttons */}
          <div className="flex flex-wrap gap-2">
            {form.skills.map((skill) => (
              <button
                key={skill}
                type="button"
                onClick={() => removeSkill(skill)}
                aria-label={`Remove skill ${skill}`}
                className="inline-flex items-center gap-2 px-3 py-1.5 rounded-md border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#1B1813] text-xs font-medium text-[#171512] dark:text-[#F7F4ED] hover:border-[#DC2626]/60 transition-colors cursor-pointer"
              >
                <span>{skill}</span>
                <X className="h-3.5 w-3.5 text-[#787062]" aria-hidden="true" />
              </button>
            ))}
            {form.skills.length === 0 && (
              <p className="text-xs text-[#787062]">No skills added yet.</p>
            )}
          </div>

          {suggestedSkills.length > 0 && (
            <div className="pt-4 border-t border-[#E4DDD0] dark:border-[#29241D]">
              <p className="text-xs text-[#787062] dark:text-[#8C8578] mb-2">
                Quick add for {form.targetRole}:
              </p>
              <div className="flex flex-wrap gap-2">
                {suggestedSkills.map((suggested) => (
                  <button
                    key={suggested}
                    type="button"
                    onClick={() => addSkill(suggested)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-dashed border-[#D8CFC0] dark:border-[#342E25] text-xs text-[#5C5549] dark:text-[#B5AEA1] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] hover:text-[#171512] dark:hover:text-[#F7F4ED] transition-colors cursor-pointer"
                  >
                    <Plus className="h-3 w-3" aria-hidden="true" />
                    <span>{suggested}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>

        {/* Actions */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => navigate('dashboard')}
            className="h-11 px-5 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] text-sm font-medium text-[#5C5549] dark:text-[#B5AEA1] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
          >
            {isOnboarding ? 'Skip to Dashboard' : 'Back to Dashboard'}
          </button>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center justify-center gap-2 h-11 px-6 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold transition-colors cursor-pointer disabled:opacity-60"
          >
            {saving ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Saving…</span>
              </>
            ) : (
              <>
                <span>{isOnboarding ? 'Save & Open Dashboard' : 'Save Profile Changes'}</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
