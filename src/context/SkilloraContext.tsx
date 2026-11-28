import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { DEFAULT_DEMO_PROFILE, ROLE_CATALOG } from '../data/roleCatalog';
import { skilloraApi, skilloraStorage } from '../services/skilloraApi';
import type {
  ActivityItem,
  AnalysisResult,
  AppView,
  AuthSession,
  InterviewEvaluation,
  ResumeFileMeta,
  RoadmapStep,
  TargetRole,
  ThemeMode,
  UserProfile,
} from '../types/skillora';
import {
  calculateProfileCompletion,
  evaluateDemoInterview,
  generateLearningRoadmap,
  runLocalDemoAnalysis,
} from '../utils/careerEngine';

interface SkilloraContextValue {
  theme: ThemeMode;
  toggleTheme: () => void;
  view: AppView;
  authMode: 'signin' | 'signup';
  setAuthMode: (mode: 'signin' | 'signup') => void;
  navigate: (nextView: AppView) => void;
  auth: AuthSession | null;
  profile: UserProfile;
  profileCompletion: number;
  resume: ResumeFileMeta | null;
  jobDescription: string;
  setJobDescription: (jd: string) => void;
  analyses: AnalysisResult[];
  latestAnalysis: AnalysisResult | null;
  roadmapSteps: RoadmapStep[];
  completedStepIds: string[];
  roadmapProgressPct: number;
  interviewAnswers: Record<string, string>;
  interviewEvaluation: InterviewEvaluation | null;
  activities: ActivityItem[];
  signInDemo: (email: string, fullName?: string, goToOnboarding?: boolean) => Promise<void>;
  continueAsDemoUser: () => Promise<void>;
  signOutDemo: () => void;
  updateProfile: (nextProfile: UserProfile) => Promise<void>;
  setTargetRole: (role: TargetRole) => void;
  uploadResume: (resumeMeta: ResumeFileMeta) => void;
  removeResume: () => void;
  executeAnalysis: (params?: { targetRole?: TargetRole; jobDescription?: string }) => Promise<AnalysisResult>;
  toggleRoadmapStep: (stepId: string) => void;
  setInterviewAnswer: (questionId: string, answer: string) => void;
  finishInterview: () => InterviewEvaluation;
  restartInterview: () => void;
  selectAnalysisById: (id: string) => void;
  activeAnalysisId: string | null;
}

const VALID_VIEWS: AppView[] = [
  'landing',
  'auth',
  'onboarding',
  'dashboard',
  'analyze',
  'results',
  'readiness',
  'skills',
  'roadmap',
  'interview',
  'profile',
];

const DEFAULT_ACTIVITIES: ActivityItem[] = [
  {
    id: 'act-seed-1',
    type: 'profile',
    title: 'Demo workspace initialized',
    detail: 'Sample student profile ready for Frontend Developer readiness tracking.',
    timestamp: new Date(Date.now() - 3600_000 * 2).toISOString(),
  },
];

function createSeedAnalysis(profile: UserProfile): AnalysisResult {
  const sampleResume: ResumeFileMeta = {
    id: 'seed-resume-1',
    name: 'Aarav_Mehta_Resume_2026.pdf',
    size: 194_560,
    mimeType: 'application/pdf',
    extension: 'pdf',
    uploadedAt: new Date(Date.now() - 3600_000).toISOString(),
    isSample: true,
    detectedKeywords: [...profile.skills],
  };
  return runLocalDemoAnalysis({
    profile,
    resume: sampleResume,
    jobDescription: ROLE_CATALOG[profile.targetRole].sampleJobDescription,
    targetRole: profile.targetRole,
  });
}

function getInitialView(isAuthenticated: boolean): AppView {
  if (typeof window === 'undefined') return 'landing';
  const params = new URLSearchParams(window.location.search);
  if (params.get('autostart') === '1') {
    return 'dashboard';
  }
  const hash = window.location.hash.replace(/^#\/?/, '') as AppView;
  if (VALID_VIEWS.includes(hash)) {
    if (hash === 'landing' || hash === 'auth') return hash;
    return isAuthenticated ? hash : 'auth';
  }
  return 'landing';
}

const SkilloraContext = createContext<SkilloraContextValue | null>(null);

export function SkilloraProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<ThemeMode>(() => skilloraStorage.getTheme());
  const [auth, setAuth] = useState<AuthSession | null>(() => {
    const params = new URLSearchParams(window.location.search);
    const stored = skilloraStorage.getAuth();
    if (stored) return stored;
    if (params.get('autostart') === '1') {
      const autoSession: AuthSession = {
        isAuthenticated: true,
        mode: 'demo-local',
        userName: DEFAULT_DEMO_PROFILE.fullName,
        email: DEFAULT_DEMO_PROFILE.email,
        signedInAt: new Date().toISOString(),
      };
      skilloraStorage.setAuth(autoSession);
      return autoSession;
    }
    return null;
  });

  const [view, setView] = useState<AppView>(() => getInitialView(Boolean(auth?.isAuthenticated)));
  const [authMode, setAuthMode] = useState<'signin' | 'signup'>('signin');
  const [profile, setProfile] = useState<UserProfile>(() =>
    skilloraStorage.getProfile(DEFAULT_DEMO_PROFILE)
  );
  const [resume, setResume] = useState<ResumeFileMeta | null>(() => skilloraStorage.getResume());
  const [jobDescription, setJobDescriptionState] = useState<string>(() =>
    skilloraStorage.getJobDescription()
  );
  const [analyses, setAnalyses] = useState<AnalysisResult[]>(() => {
    const saved = skilloraStorage.getAnalyses();
    if (saved.length > 0) return saved;
    const seeded = [createSeedAnalysis(skilloraStorage.getProfile(DEFAULT_DEMO_PROFILE))];
    skilloraStorage.setAnalyses(seeded);
    return seeded;
  });
  const [activeAnalysisId, setActiveAnalysisId] = useState<string | null>(
    () => analyses[0]?.id ?? null
  );
  const [completedStepIds, setCompletedStepIds] = useState<string[]>(() =>
    skilloraStorage.getCompletedRoadmapSteps()
  );
  const [interviewAnswers, setInterviewAnswers] = useState<Record<string, string>>(() =>
    skilloraStorage.getInterviewAnswers()
  );
  const [interviewEvaluation, setInterviewEvaluation] = useState<InterviewEvaluation | null>(() =>
    skilloraStorage.getInterviewEvaluation()
  );
  const [activities, setActivities] = useState<ActivityItem[]>(() =>
    skilloraStorage.getActivities(DEFAULT_ACTIVITIES)
  );

  const isAuthenticatedRef = React.useRef<boolean>(Boolean(auth?.isAuthenticated));
  isAuthenticatedRef.current = Boolean(auth?.isAuthenticated);

  // Sync theme to document root + localStorage
  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    skilloraStorage.setTheme(theme);
  }, [theme]);

  // Keep hash synchronized for clean navigation and refresh resilience
  useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash.replace(/^#\/?/, '') as AppView;
      if (VALID_VIEWS.includes(hash)) {
        if (hash !== 'landing' && hash !== 'auth' && !isAuthenticatedRef.current) {
          setView('auth');
        } else {
          setView(hash);
        }
      }
    };
    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  const pushActivity = useCallback((item: Omit<ActivityItem, 'id' | 'timestamp'>) => {
    setActivities((prev) => {
      const next: ActivityItem[] = [
        {
          ...item,
          id: `act-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          timestamp: new Date().toISOString(),
        },
        ...prev,
      ].slice(0, 12);
      skilloraStorage.setActivities(next);
      return next;
    });
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const navigate = useCallback((nextView: AppView) => {
    const protectedViews: AppView[] = [
      'onboarding',
      'dashboard',
      'analyze',
      'results',
      'readiness',
      'skills',
      'roadmap',
      'interview',
      'profile',
    ];
    const target =
      protectedViews.includes(nextView) && !isAuthenticatedRef.current ? 'auth' : nextView;
    setView(target);
    if (typeof window !== 'undefined') {
      window.location.hash = `#/${target}`;
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, []);

  const signInDemo = useCallback(
    async (email: string, fullName?: string, goToOnboarding = false) => {
      const session = await skilloraApi.demoSignIn(email, fullName);
      isAuthenticatedRef.current = true;
      setAuth(session);
      setProfile((prev) => {
        const updated: UserProfile = {
          ...prev,
          fullName: fullName?.trim() ? fullName.trim() : prev.fullName || session.userName,
          email: session.email,
        };
        skilloraStorage.setProfile(updated);
        return updated;
      });
      pushActivity({
        type: 'auth',
        title: goToOnboarding ? 'Created demo Skillora account' : 'Signed in to demo workspace',
        detail: `Session active for ${session.email}.`,
      });
      const destination: AppView = goToOnboarding ? 'onboarding' : 'dashboard';
      setView(destination);
      window.location.hash = `#/${destination}`;
      window.scrollTo({ top: 0, behavior: 'smooth' });
    },
    [pushActivity]
  );

  const continueAsDemoUser = useCallback(async () => {
    await signInDemo(
      profile.email || DEFAULT_DEMO_PROFILE.email,
      profile.fullName || DEFAULT_DEMO_PROFILE.fullName,
      false
    );
  }, [profile.email, profile.fullName, signInDemo]);

  const signOutDemo = useCallback(() => {
    isAuthenticatedRef.current = false;
    skilloraStorage.setAuth(null);
    setAuth(null);
    setView('landing');
    window.location.hash = '#/landing';
  }, []);

  const updateProfile = useCallback(
    async (nextProfile: UserProfile) => {
      const saved = await skilloraApi.saveUserProfile(nextProfile);
      setProfile(saved);
      if (auth) {
        const updatedAuth: AuthSession = {
          ...auth,
          userName: saved.fullName,
          email: saved.email,
        };
        setAuth(updatedAuth);
        skilloraStorage.setAuth(updatedAuth);
      }
      pushActivity({
        type: 'profile',
        title: 'Updated career profile',
        detail: `Target role set to ${saved.targetRole} (${saved.skills.length} skills listed).`,
      });
    },
    [auth, pushActivity]
  );

  const setTargetRole = useCallback(
    (role: TargetRole) => {
      setProfile((prev) => {
        if (prev.targetRole === role) return prev;
        const updated = { ...prev, targetRole: role, updatedAt: new Date().toISOString() };
        skilloraStorage.setProfile(updated);
        return updated;
      });
    },
    []
  );

  const uploadResume = useCallback(
    (resumeMeta: ResumeFileMeta) => {
      setResume(resumeMeta);
      skilloraStorage.setResume(resumeMeta);
      pushActivity({
        type: 'resume',
        title: 'Uploaded resume file',
        detail: `${resumeMeta.name} (${resumeMeta.extension.toUpperCase()}) ready for analysis.`,
      });
    },
    [pushActivity]
  );

  const removeResume = useCallback(() => {
    setResume(null);
    skilloraStorage.setResume(null);
    pushActivity({
      type: 'resume',
      title: 'Removed uploaded resume',
      detail: 'Resume slot cleared.',
    });
  }, [pushActivity]);

  const setJobDescription = useCallback((jd: string) => {
    setJobDescriptionState(jd);
    skilloraStorage.setJobDescription(jd);
  }, []);

  const executeAnalysis = useCallback(
    async (params?: { targetRole?: TargetRole; jobDescription?: string }) => {
      const chosenRole = params?.targetRole ?? profile.targetRole;
      const chosenJd = params?.jobDescription ?? jobDescription;
      if (!resume) {
        throw new Error('Please upload a PDF or DOCX resume before starting analysis.');
      }
      if (chosenJd.trim().length < 40) {
        throw new Error('Please enter a job description (at least 40 characters).');
      }

      if (chosenRole !== profile.targetRole) {
        setTargetRole(chosenRole);
      }

      const result = await skilloraApi.runCareerAnalysis({
        profile: { ...profile, targetRole: chosenRole },
        resume,
        jobDescription: chosenJd,
        targetRole: chosenRole,
      });

      setAnalyses((prev) => {
        const next = [result, ...prev].slice(0, 10);
        skilloraStorage.setAnalyses(next);
        return next;
      });
      setActiveAnalysisId(result.id);
      pushActivity({
        type: 'analysis',
        title: `Completed ${chosenRole} analysis`,
        detail: `Overall readiness: ${result.overallReadinessScore}% · Match: ${result.resumeJobMatchScore}% (Demo mode).`,
      });
      return result;
    },
    [jobDescription, profile, pushActivity, resume, setTargetRole]
  );

  const latestAnalysis = useMemo(() => {
    if (analyses.length === 0) return null;
    if (activeAnalysisId) {
      return analyses.find((a) => a.id === activeAnalysisId) ?? analyses[0];
    }
    return analyses[0];
  }, [activeAnalysisId, analyses]);

  const selectAnalysisById = useCallback((id: string) => {
    setActiveAnalysisId(id);
  }, []);

  const roadmapSteps = useMemo(() => {
    const analysisForRole =
      latestAnalysis && latestAnalysis.targetRole === profile.targetRole
        ? latestAnalysis
        : null;
    return generateLearningRoadmap(profile.targetRole, analysisForRole);
  }, [latestAnalysis, profile.targetRole]);

  const toggleRoadmapStep = useCallback(
    (stepId: string) => {
      const step = roadmapSteps.find((s) => s.id === stepId);
      setCompletedStepIds((prev) => {
        const exists = prev.includes(stepId);
        const next = exists ? prev.filter((id) => id !== stepId) : [...prev, stepId];
        skilloraStorage.setCompletedRoadmapSteps(next);
        if (step) {
          pushActivity({
            type: 'roadmap',
            title: exists ? `Reopened roadmap step` : `Completed roadmap step`,
            detail: `${step.title} (${step.skill}).`,
          });
        }
        return next;
      });
    },
    [pushActivity, roadmapSteps]
  );

  const roadmapProgressPct = useMemo(() => {
    if (roadmapSteps.length === 0) return 0;
    const completedForCurrentRole = roadmapSteps.filter((s) =>
      completedStepIds.includes(s.id)
    ).length;
    return Math.round((completedForCurrentRole / roadmapSteps.length) * 100);
  }, [completedStepIds, roadmapSteps]);

  const setInterviewAnswer = useCallback((questionId: string, answer: string) => {
    setInterviewAnswers((prev) => {
      const next = { ...prev, [questionId]: answer };
      skilloraStorage.setInterviewAnswers(next);
      return next;
    });
  }, []);

  const finishInterview = useCallback(() => {
    const questions = ROLE_CATALOG[profile.targetRole].interviewQuestions;
    const evaluation = evaluateDemoInterview(profile.targetRole, questions, interviewAnswers);
    setInterviewEvaluation(evaluation);
    skilloraStorage.setInterviewEvaluation(evaluation);
    pushActivity({
      type: 'interview',
      title: `Finished ${profile.targetRole} mock interview`,
      detail: `Answered ${evaluation.answeredCount}/${evaluation.totalQuestions} questions · Demo rubric score ${evaluation.overallScore}%.`,
    });
    return evaluation;
  }, [interviewAnswers, profile.targetRole, pushActivity]);

  const restartInterview = useCallback(() => {
    const questions = ROLE_CATALOG[profile.targetRole].interviewQuestions;
    setInterviewAnswers((prev) => {
      const next = { ...prev };
      for (const q of questions) {
        delete next[q.id];
      }
      skilloraStorage.setInterviewAnswers(next);
      return next;
    });
    setInterviewEvaluation(null);
    skilloraStorage.setInterviewEvaluation(null);
  }, [profile.targetRole]);

  const profileCompletion = useMemo(() => calculateProfileCompletion(profile), [profile]);

  const value: SkilloraContextValue = {
    theme,
    toggleTheme,
    view,
    authMode,
    setAuthMode,
    navigate,
    auth,
    profile,
    profileCompletion,
    resume,
    jobDescription,
    setJobDescription,
    analyses,
    latestAnalysis,
    roadmapSteps,
    completedStepIds,
    roadmapProgressPct,
    interviewAnswers,
    interviewEvaluation,
    activities,
    signInDemo,
    continueAsDemoUser,
    signOutDemo,
    updateProfile,
    setTargetRole,
    uploadResume,
    removeResume,
    executeAnalysis,
    toggleRoadmapStep,
    setInterviewAnswer,
    finishInterview,
    restartInterview,
    selectAnalysisById,
    activeAnalysisId,
  };

  return <SkilloraContext.Provider value={value}>{children}</SkilloraContext.Provider>;
}

export function useSkillora(): SkilloraContextValue {
  const ctx = useContext(SkilloraContext);
  if (!ctx) {
    throw new Error('useSkillora must be used inside SkilloraProvider');
  }
  return ctx;
}
