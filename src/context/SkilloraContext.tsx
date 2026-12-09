import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { ApiError, configureApiAuth } from '../services/apiClient';
import {
  createEmptyUserProfile,
  mapBackendActivity,
  mapBackendAnalysisToResult,
  mapBackendProfileToUserProfile,
  mapBackendRoadmapStep,
} from '../services/backendMappers';
import { skilloraApi, skilloraStorage } from '../services/skilloraApi';
import type {
  BackendInterviewEvaluation,
  BackendInterviewPracticeItem,
  BackendInterviewQuestion,
  BackendJobRole,
  BackendJobRoleCreate,
  BackendProgressSummary,
  BackendResume,
  BackendResumeAnalysis,
  BackendResumeText,
} from '../types/api';
import type {
  ActivityItem,
  AnalysisResult,
  AppView,
  AuthSession,
  RoadmapStep,
  TargetRole,
  ThemeMode,
  UserProfile,
} from '../types/skillora';
import { calculateProfileCompletion } from '../utils/careerEngine';

interface SkilloraContextValue {
  theme: ThemeMode;
  toggleTheme: () => void;
  view: AppView;
  authMode: 'signin' | 'signup';
  setAuthMode: (mode: 'signin' | 'signup') => void;
  navigate: (nextView: AppView) => void;
  auth: AuthSession | null;
  authInitializing: boolean;
  authNotice: string | null;
  clearAuthNotice: () => void;
  workspaceLoading: boolean;
  workspaceError: string | null;
  refreshWorkspace: () => Promise<void>;

  // Profile
  profile: UserProfile;
  profileCompletion: number;
  updateProfile: (nextProfile: UserProfile) => Promise<void>;
  setTargetRole: (role: TargetRole) => void;

  // Resumes
  resumes: BackendResume[];
  selectedResumeId: number | null;
  setSelectedResumeId: (id: number | null) => void;
  uploadResumeFile: (file: File, onProgress?: (pct: number) => void) => Promise<BackendResume>;
  deleteResumeById: (resumeId: number) => Promise<void>;
  extractResumeText: (resumeId: number) => Promise<BackendResumeText>;

  // Jobs & Job Description
  jobs: BackendJobRole[];
  selectedJobId: number | null;
  setSelectedJobId: (id: number | null) => void;
  createCustomJob: (payload: BackendJobRoleCreate) => Promise<BackendJobRole>;
  jobDescription: string;
  setJobDescription: (jd: string) => void;

  // Analyses & Skill Gaps
  analyses: AnalysisResult[];
  latestAnalysis: AnalysisResult | null;
  activeAnalysisId: string | null;
  selectAnalysisById: (id: string) => Promise<void>;
  executeAnalysis: (params: {
    resumeId?: number | null;
    file?: File | null;
    jobId?: number | null;
    customJobTitle?: string;
    customJobDescription?: string;
    onUploadProgress?: (pct: number) => void;
  }) => Promise<AnalysisResult>;

  // Learning Roadmap
  roadmapSteps: RoadmapStep[];
  completedStepIds: string[];
  roadmapProgressPct: number;
  generateRoadmapForSelection: (resumeId: number, jobId: number) => Promise<RoadmapStep[]>;
  toggleRoadmapStep: (stepId: string) => Promise<void>;
  updateRoadmapStepStatus: (
    roadmapId: number,
    status: 'pending' | 'in_progress' | 'completed'
  ) => Promise<void>;

  // Interview Practice
  interviewQuestions: BackendInterviewQuestion[];
  interviewJobTitle: string;
  interviewJobId: number | null;
  interviewAnswers: Record<string, string>;
  interviewEvaluations: Record<string, BackendInterviewEvaluation>;
  interviewHistory: BackendInterviewPracticeItem[];
  generateInterviewSession: (params: {
    jobId: number;
    resumeId?: number;
    numQuestions?: number;
    categories?: string[];
  }) => Promise<void>;
  setInterviewAnswer: (key: string, answer: string) => void;
  submitInterviewQuestionAnswer: (params: {
    questionKey: string;
    interviewId?: number | null;
    jobId?: number | null;
    question: string;
    answer: string;
    jobTitle?: string;
    category?: string;
    expectedPoints?: string[];
  }) => Promise<BackendInterviewEvaluation>;
  restartInterview: () => void;

  // Progress & Activities
  progressSummary: BackendProgressSummary | null;
  activities: ActivityItem[];

  // Auth Actions
  registerAccount: (params: {
    fullName: string;
    email: string;
    password: string;
  }) => Promise<void>;
  signIn: (params: { email: string; password: string }) => Promise<void>;
  signOut: () => Promise<void>;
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

const PROTECTED_VIEWS: AppView[] = [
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

function getInitialView(isAuthenticated: boolean): AppView {
  if (typeof window === 'undefined') return 'landing';
  const hash = window.location.hash.replace(/^#\/?/, '') as AppView;
  if (VALID_VIEWS.includes(hash)) {
    if (hash === 'landing' || hash === 'auth') return hash;
    return isAuthenticated ? hash : 'auth';
  }
  return isAuthenticated ? 'dashboard' : 'landing';
}

const SkilloraContext = createContext<SkilloraContextValue | null>(null);

export function SkilloraProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<ThemeMode>(() => skilloraStorage.getTheme());
  const [auth, setAuth] = useState<AuthSession | null>(() => skilloraStorage.getAuth());
  const [authInitializing, setAuthInitializing] = useState<boolean>(() =>
    Boolean(skilloraStorage.getAuth()?.accessToken)
  );
  const [authNotice, setAuthNotice] = useState<string | null>(null);
  const [view, setView] = useState<AppView>(() =>
    getInitialView(Boolean(skilloraStorage.getAuth()?.accessToken))
  );
  const [authMode, setAuthMode] = useState<'signin' | 'signup'>('signin');

  const [workspaceLoading, setWorkspaceLoading] = useState(false);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);

  const [profile, setProfile] = useState<UserProfile>(() => createEmptyUserProfile());
  const [resumes, setResumes] = useState<BackendResume[]>([]);
  const [selectedResumeId, setSelectedResumeIdState] = useState<number | null>(null);
  const [jobs, setJobs] = useState<BackendJobRole[]>([]);
  const [selectedJobId, setSelectedJobIdState] = useState<number | null>(null);
  const [jobDescription, setJobDescription] = useState<string>('');

  const [rawAnalyses, setRawAnalyses] = useState<BackendResumeAnalysis[]>([]);
  const [activeAnalysisId, setActiveAnalysisId] = useState<string | null>(null);

  const [rawRoadmapSteps, setRawRoadmapSteps] = useState<
    { step: import('../types/api').BackendRoadmapStep; jobTitle?: string }[]
  >([]);

  const [interviewQuestions, setInterviewQuestions] = useState<BackendInterviewQuestion[]>([]);
  const [interviewJobTitle, setInterviewJobTitle] = useState<string>('');
  const [interviewJobId, setInterviewJobId] = useState<number | null>(null);
  const [interviewAnswers, setInterviewAnswers] = useState<Record<string, string>>({});
  const [interviewEvaluations, setInterviewEvaluations] = useState<
    Record<string, BackendInterviewEvaluation>
  >({});
  const [interviewHistory, setInterviewHistory] = useState<BackendInterviewPracticeItem[]>([]);

  const [progressSummary, setProgressSummary] = useState<BackendProgressSummary | null>(null);

  const authRef = useRef<AuthSession | null>(auth);
  authRef.current = auth;
  const isAuthenticatedRef = useRef<boolean>(Boolean(auth?.isAuthenticated && auth?.accessToken));
  isAuthenticatedRef.current = Boolean(auth?.isAuthenticated && auth?.accessToken);

  const resetUserState = useCallback(() => {
    setProfile(createEmptyUserProfile());
    setResumes([]);
    setSelectedResumeIdState(null);
    setJobs([]);
    setSelectedJobIdState(null);
    setJobDescription('');
    setRawAnalyses([]);
    setActiveAnalysisId(null);
    setRawRoadmapSteps([]);
    setInterviewQuestions([]);
    setInterviewJobTitle('');
    setInterviewJobId(null);
    setInterviewAnswers({});
    setInterviewEvaluations({});
    setInterviewHistory([]);
    setProgressSummary(null);
    setWorkspaceError(null);
  }, []);

  const handleUnauthorized = useCallback(() => {
    if (!authRef.current) return;
    skilloraStorage.setAuth(null);
    authRef.current = null;
    isAuthenticatedRef.current = false;
    setAuth(null);
    resetUserState();
    setAuthNotice('Your session has expired. Please sign in again.');
    setAuthMode('signin');
    setView('auth');
    if (typeof window !== 'undefined') {
      window.location.hash = '#/auth';
    }
  }, [resetUserState]);

  useEffect(() => {
    configureApiAuth({
      getToken: () => authRef.current?.accessToken ?? null,
      onUnauthorized: handleUnauthorized,
    });
  }, [handleUnauthorized]);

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

  // Keep hash synchronized and enforce protected views
  useEffect(() => {
    const enforceHash = () => {
      const hash = window.location.hash.replace(/^#\/?/, '') as AppView;
      if (VALID_VIEWS.includes(hash)) {
        if (PROTECTED_VIEWS.includes(hash) && !isAuthenticatedRef.current) {
          setView('auth');
          window.location.hash = '#/auth';
        } else {
          setView(hash);
        }
      }
    };
    enforceHash();
    window.addEventListener('hashchange', enforceHash);
    return () => window.removeEventListener('hashchange', enforceHash);
  }, []);

  const refreshWorkspace = useCallback(async () => {
    if (!authRef.current?.accessToken) return;
    setWorkspaceLoading(true);
    setWorkspaceError(null);
    try {
      const [user, bp, resumeList, jobList, analysisList, roadmapList, historyList, summary] =
        await Promise.all([
          skilloraApi.getMe(),
          skilloraApi.getProfile(),
          skilloraApi.listResumes(),
          skilloraApi.listJobs(),
          skilloraApi.getAnalysisHistory(),
          skilloraApi.getRoadmap(),
          skilloraApi.getInterviewHistory(),
          skilloraApi.getProgressSummary(),
        ]);

      const prefs = skilloraStorage.getUserPrefs(user.user_id);
      const mappedProfile = mapBackendProfileToUserProfile(user, bp, prefs);
      setProfile(mappedProfile);

      if (authRef.current) {
        const updatedAuth: AuthSession = {
          ...authRef.current,
          userId: user.user_id,
          userName: user.full_name,
          email: user.email,
        };
        setAuth(updatedAuth);
        authRef.current = updatedAuth;
        skilloraStorage.setAuth(updatedAuth);
      }

      setResumes(resumeList);
      const preferredResumeId =
        prefs.selectedResumeId && resumeList.some((r) => r.resume_id === prefs.selectedResumeId)
          ? prefs.selectedResumeId
          : resumeList[resumeList.length - 1]?.resume_id ?? null;
      setSelectedResumeIdState(preferredResumeId);

      setJobs(jobList);
      const matchingRoleJob =
        (prefs.selectedJobId && jobList.find((j) => j.job_id === prefs.selectedJobId)) ||
        jobList.find((j) => j.job_title === mappedProfile.targetRole) ||
        jobList[0] ||
        null;
      setSelectedJobIdState(matchingRoleJob?.job_id ?? null);
      if (matchingRoleJob) {
        setJobDescription(matchingRoleJob.job_description);
      }

      setRawAnalyses(analysisList);
      setActiveAnalysisId((prev) =>
        prev && analysisList.some((a) => String(a.analysis_id) === prev)
          ? prev
          : analysisList[0]
            ? String(analysisList[0].analysis_id)
            : null
      );

      const jobTitleMap = new Map(jobList.map((j) => [j.job_id, j.job_title]));
      setRawRoadmapSteps(
        roadmapList.map((step) => ({
          step,
          jobTitle: step.job_id ? jobTitleMap.get(step.job_id) : undefined,
        }))
      );

      setInterviewHistory(historyList);
      setProgressSummary(summary);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        return;
      }
      setWorkspaceError(
        err instanceof Error ? err.message : 'Unable to load workspace data from backend.'
      );
    } finally {
      setWorkspaceLoading(false);
    }
  }, []);

  // Hydrate authenticated session on initial mount
  useEffect(() => {
    let active = true;
    const init = async () => {
      if (!authRef.current?.accessToken) {
        setAuthInitializing(false);
        return;
      }
      try {
        await refreshWorkspace();
      } finally {
        if (active) setAuthInitializing(false);
      }
    };
    init();
    return () => {
      active = false;
    };
  }, [refreshWorkspace]);

  const refreshSummaryOnly = useCallback(async () => {
    try {
      const summary = await skilloraApi.getProgressSummary();
      setProgressSummary(summary);
    } catch {
      // Non-blocking secondary refresh
    }
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const navigate = useCallback((nextView: AppView) => {
    const target =
      PROTECTED_VIEWS.includes(nextView) && !isAuthenticatedRef.current ? 'auth' : nextView;
    setView(target);
    if (typeof window !== 'undefined') {
      window.location.hash = `#/${target}`;
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, []);

  const clearAuthNotice = useCallback(() => setAuthNotice(null), []);

  const registerAccount = useCallback(
    async ({ fullName, email, password }: { fullName: string; email: string; password: string }) => {
      setAuthNotice(null);
      await skilloraApi.register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
      });
      const tokenResp = await skilloraApi.login({
        email: email.trim(),
        password,
      });
      const provisionalSession: AuthSession = {
        isAuthenticated: true,
        mode: 'api',
        accessToken: tokenResp.access_token,
        userId: 0,
        userName: fullName.trim(),
        email: email.trim(),
        signedInAt: new Date().toISOString(),
      };
      authRef.current = provisionalSession;
      isAuthenticatedRef.current = true;
      setAuth(provisionalSession);
      skilloraStorage.setAuth(provisionalSession);

      await refreshWorkspace();
      setView('onboarding');
      if (typeof window !== 'undefined') {
        window.location.hash = '#/onboarding';
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }
    },
    [refreshWorkspace]
  );

  const signIn = useCallback(
    async ({ email, password }: { email: string; password: string }) => {
      setAuthNotice(null);
      const tokenResp = await skilloraApi.login({
        email: email.trim(),
        password,
      });
      const provisionalSession: AuthSession = {
        isAuthenticated: true,
        mode: 'api',
        accessToken: tokenResp.access_token,
        userId: 0,
        userName: email.trim(),
        email: email.trim(),
        signedInAt: new Date().toISOString(),
      };
      authRef.current = provisionalSession;
      isAuthenticatedRef.current = true;
      setAuth(provisionalSession);
      skilloraStorage.setAuth(provisionalSession);

      await refreshWorkspace();
      setView('dashboard');
      if (typeof window !== 'undefined') {
        window.location.hash = '#/dashboard';
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }
    },
    [refreshWorkspace]
  );

  const signOut = useCallback(async () => {
    try {
      if (authRef.current?.accessToken) {
        await skilloraApi.logout();
      }
    } catch {
      // Ignore network/401 errors during logout cleanup
    } finally {
      skilloraStorage.setAuth(null);
      authRef.current = null;
      isAuthenticatedRef.current = false;
      setAuth(null);
      setAuthNotice(null);
      resetUserState();
      setView('landing');
      if (typeof window !== 'undefined') {
        window.location.hash = '#/landing';
      }
    }
  }, [resetUserState]);

  const updateProfile = useCallback(
    async (nextProfile: UserProfile) => {
      const parsedGradYear = nextProfile.graduationYear.trim()
        ? Number(nextProfile.graduationYear.trim())
        : null;

      const updated = await skilloraApi.updateProfile({
        college: nextProfile.college.trim() || null,
        degree: nextProfile.degree.trim() || null,
        branch: nextProfile.branch?.trim() || null,
        graduation_year:
          parsedGradYear && Number.isFinite(parsedGradYear) ? parsedGradYear : null,
        skills: nextProfile.skills.join(', ') || null,
      });

      const userId = authRef.current?.userId || updated.user_id;
      const existingPrefs = skilloraStorage.getUserPrefs(userId);
      skilloraStorage.setUserPrefs(userId, {
        ...existingPrefs,
        targetRole: nextProfile.targetRole,
        experienceLevel: nextProfile.experienceLevel,
        careerInterest: nextProfile.careerInterest,
      });

      setProfile((prev) => ({
        ...prev,
        ...nextProfile,
        userId: updated.user_id,
        updatedAt: new Date().toISOString(),
      }));
      await refreshSummaryOnly();
    },
    [refreshSummaryOnly]
  );

  const setTargetRole = useCallback(
    (role: TargetRole) => {
      setProfile((prev) => ({ ...prev, targetRole: role }));
      const matchingJob = jobs.find((j) => j.job_title === role);
      if (matchingJob) {
        setSelectedJobIdState(matchingJob.job_id);
        setJobDescription(matchingJob.job_description);
      }
      if (authRef.current?.userId) {
        const existingPrefs = skilloraStorage.getUserPrefs(authRef.current.userId);
        skilloraStorage.setUserPrefs(authRef.current.userId, {
          ...existingPrefs,
          targetRole: role,
          selectedJobId: matchingJob?.job_id ?? existingPrefs.selectedJobId,
        });
      }
    },
    [jobs]
  );

  const setSelectedResumeId = useCallback((id: number | null) => {
    setSelectedResumeIdState(id);
    if (authRef.current?.userId) {
      const prefs = skilloraStorage.getUserPrefs(authRef.current.userId);
      skilloraStorage.setUserPrefs(authRef.current.userId, { ...prefs, selectedResumeId: id });
    }
  }, []);

  const setSelectedJobId = useCallback(
    (id: number | null) => {
      setSelectedJobIdState(id);
      const found = jobs.find((j) => j.job_id === id);
      if (found) {
        setJobDescription(found.job_description);
      }
      if (authRef.current?.userId) {
        const prefs = skilloraStorage.getUserPrefs(authRef.current.userId);
        skilloraStorage.setUserPrefs(authRef.current.userId, { ...prefs, selectedJobId: id });
      }
    },
    [jobs]
  );

  const uploadResumeFile = useCallback(
    async (file: File, onProgress?: (pct: number) => void): Promise<BackendResume> => {
      const created = await skilloraApi.uploadResume(file, onProgress);
      setResumes((prev) => [created, ...prev.filter((r) => r.resume_id !== created.resume_id)]);
      setSelectedResumeId(created.resume_id);
      await refreshSummaryOnly();
      return created;
    },
    [refreshSummaryOnly, setSelectedResumeId]
  );

  const deleteResumeById = useCallback(
    async (resumeId: number) => {
      await skilloraApi.deleteResume(resumeId);
      setResumes((prev) => {
        const next = prev.filter((r) => r.resume_id !== resumeId);
        if (selectedResumeId === resumeId) {
          setSelectedResumeId(next[0]?.resume_id ?? null);
        }
        return next;
      });
      setRawAnalyses((prev) => prev.filter((a) => a.resume_id !== resumeId));
      await refreshSummaryOnly();
    },
    [refreshSummaryOnly, selectedResumeId, setSelectedResumeId]
  );

  const extractResumeText = useCallback((resumeId: number) => {
    return skilloraApi.getResumeText(resumeId);
  }, []);

  const createCustomJob = useCallback(async (payload: BackendJobRoleCreate) => {
    const created = await skilloraApi.createJob(payload);
    setJobs((prev) => {
      const exists = prev.some((j) => j.job_id === created.job_id);
      return exists ? prev : [...prev, created];
    });
    setSelectedJobIdState(created.job_id);
    setJobDescription(created.job_description);
    return created;
  }, []);

  const profileCompletion = useMemo(() => calculateProfileCompletion(profile), [profile]);

  const analyses = useMemo(() => {
    const jobMap = new Map(jobs.map((j) => [j.job_id, j]));
    return rawAnalyses.map((a) =>
      mapBackendAnalysisToResult(a, profileCompletion, jobMap.get(a.job_id) ?? null)
    );
  }, [jobs, profileCompletion, rawAnalyses]);

  const latestAnalysis = useMemo(() => {
    if (analyses.length === 0) return null;
    if (activeAnalysisId) {
      return analyses.find((a) => a.id === activeAnalysisId) ?? analyses[0];
    }
    return analyses[0];
  }, [activeAnalysisId, analyses]);

  const selectAnalysisById = useCallback(async (id: string) => {
    setActiveAnalysisId(id);
    const numId = Number(id);
    if (!Number.isFinite(numId)) return;
    try {
      const detail = await skilloraApi.getAnalysisDetail(numId);
      setRawAnalyses((prev) =>
        prev.map((item) => (item.analysis_id === detail.analysis_id ? detail : item))
      );
    } catch {
      // Fallback to existing summary entry if detail fetch fails
    }
  }, []);

  const executeAnalysis = useCallback(
    async ({
      resumeId,
      file,
      jobId,
      customJobTitle,
      customJobDescription,
      onUploadProgress,
    }: {
      resumeId?: number | null;
      file?: File | null;
      jobId?: number | null;
      customJobTitle?: string;
      customJobDescription?: string;
      onUploadProgress?: (pct: number) => void;
    }): Promise<AnalysisResult> => {
      let targetJobId = jobId ?? selectedJobId;
      const selectedJob = jobs.find((j) => j.job_id === targetJobId);
      const trimmedCustomJd = (customJobDescription ?? '').trim();

      if (
        trimmedCustomJd &&
        (!selectedJob || trimmedCustomJd !== selectedJob.job_description.trim())
      ) {
        const createdJob = await createCustomJob({
          job_title: (customJobTitle || selectedJob?.job_title || profile.targetRole).trim(),
          company: 'Custom Target',
          job_description: trimmedCustomJd,
        });
        targetJobId = createdJob.job_id;
      }

      if (!targetJobId) {
        throw new Error('Please select a target job role before running analysis.');
      }

      let analysisResponse: BackendResumeAnalysis;
      if (file) {
        analysisResponse = await skilloraApi.runReadinessAnalysisWithUpload({
          file,
          jobId: targetJobId,
          resumeId: resumeId ?? null,
          onProgress: onUploadProgress,
        });
        const updatedResumes = await skilloraApi.listResumes();
        setResumes(updatedResumes);
        setSelectedResumeId(analysisResponse.resume_id);
      } else {
        if (!resumeId) {
          throw new Error('Please select or upload a PDF/DOCX resume before running analysis.');
        }
        analysisResponse = await skilloraApi.runReadinessAnalysis(resumeId, targetJobId);
      }

      setRawAnalyses((prev) => [
        analysisResponse,
        ...prev.filter((a) => a.analysis_id !== analysisResponse.analysis_id),
      ]);
      setActiveAnalysisId(String(analysisResponse.analysis_id));
      await refreshSummaryOnly();

      const resolvedJob =
        jobs.find((j) => j.job_id === targetJobId) ?? selectedJob ?? null;
      return mapBackendAnalysisToResult(analysisResponse, profileCompletion, resolvedJob);
    },
    [
      createCustomJob,
      jobs,
      profile.targetRole,
      profileCompletion,
      refreshSummaryOnly,
      selectedJobId,
      setSelectedResumeId,
    ]
  );

  const roadmapSteps = useMemo(() => {
    return rawRoadmapSteps.map(({ step, jobTitle }) => mapBackendRoadmapStep(step, jobTitle));
  }, [rawRoadmapSteps]);

  const completedStepIds = useMemo(
    () => roadmapSteps.filter((s) => s.status === 'completed').map((s) => s.id),
    [roadmapSteps]
  );

  const roadmapProgressPct = useMemo(() => {
    if (roadmapSteps.length === 0) return 0;
    return Math.round((completedStepIds.length / roadmapSteps.length) * 100);
  }, [completedStepIds.length, roadmapSteps.length]);

  const generateRoadmapForSelection = useCallback(
    async (resumeId: number, jobId: number) => {
      const steps = await skilloraApi.generateRoadmap(resumeId, jobId);
      const jobTitle = jobs.find((j) => j.job_id === jobId)?.job_title;
      setRawRoadmapSteps((prev) => {
        const otherJobs = prev.filter((item) => item.step.job_id !== jobId);
        const nextForJob = steps.map((step) => ({ step, jobTitle }));
        return [...nextForJob, ...otherJobs];
      });
      await refreshSummaryOnly();
      return steps.map((step) => mapBackendRoadmapStep(step, jobTitle));
    },
    [jobs, refreshSummaryOnly]
  );

  const updateRoadmapStepStatus = useCallback(
    async (roadmapId: number, status: 'pending' | 'in_progress' | 'completed') => {
      const updated = await skilloraApi.updateRoadmapStep(roadmapId, status);
      setRawRoadmapSteps((prev) =>
        prev.map((item) =>
          item.step.roadmap_id === roadmapId ? { ...item, step: updated } : item
        )
      );
      await refreshSummaryOnly();
    },
    [refreshSummaryOnly]
  );

  const toggleRoadmapStep = useCallback(
    async (stepId: string) => {
      const existing = rawRoadmapSteps.find((item) => String(item.step.roadmap_id) === stepId);
      if (!existing) return;
      const nextStatus = existing.step.status === 'completed' ? 'pending' : 'completed';
      await updateRoadmapStepStatus(existing.step.roadmap_id, nextStatus);
    },
    [rawRoadmapSteps, updateRoadmapStepStatus]
  );

  const generateInterviewSession = useCallback(
    async ({
      jobId,
      resumeId,
      numQuestions = 5,
      categories,
    }: {
      jobId: number;
      resumeId?: number;
      numQuestions?: number;
      categories?: string[];
    }) => {
      const resp = await skilloraApi.generateInterviewQuestions({
        job_id: jobId,
        resume_id: resumeId,
        num_questions: numQuestions,
        categories,
      });
      setInterviewQuestions(resp.questions);
      setInterviewJobTitle(resp.job_title);
      setInterviewJobId(resp.job_id ?? jobId);
      setInterviewAnswers({});
      setInterviewEvaluations({});
      const historyList = await skilloraApi.getInterviewHistory();
      setInterviewHistory(historyList);
    },
    []
  );

  const setInterviewAnswer = useCallback((key: string, answer: string) => {
    setInterviewAnswers((prev) => ({ ...prev, [key]: answer }));
  }, []);

  const submitInterviewQuestionAnswer = useCallback(
    async ({
      questionKey,
      interviewId,
      jobId,
      question,
      answer,
      jobTitle,
      category,
      expectedPoints,
    }: {
      questionKey: string;
      interviewId?: number | null;
      jobId?: number | null;
      question: string;
      answer: string;
      jobTitle?: string;
      category?: string;
      expectedPoints?: string[];
    }) => {
      const evalResp = await skilloraApi.submitInterviewAnswer({
        interview_id: interviewId,
        job_id: jobId,
        question,
        answer,
        job_title: jobTitle,
        category,
        expected_points: expectedPoints,
      });
      setInterviewEvaluations((prev) => ({ ...prev, [questionKey]: evalResp }));
      const [historyList] = await Promise.all([
        skilloraApi.getInterviewHistory(),
        refreshSummaryOnly(),
      ]);
      setInterviewHistory(historyList);
      return evalResp;
    },
    [refreshSummaryOnly]
  );

  const restartInterview = useCallback(() => {
    setInterviewQuestions([]);
    setInterviewJobTitle('');
    setInterviewJobId(null);
    setInterviewAnswers({});
    setInterviewEvaluations({});
  }, []);

  const activities = useMemo(() => {
    return (progressSummary?.recent_activities ?? []).map(mapBackendActivity);
  }, [progressSummary]);

  const value: SkilloraContextValue = {
    theme,
    toggleTheme,
    view,
    authMode,
    setAuthMode,
    navigate,
    auth,
    authInitializing,
    authNotice,
    clearAuthNotice,
    workspaceLoading,
    workspaceError,
    refreshWorkspace,
    profile,
    profileCompletion,
    updateProfile,
    setTargetRole,
    resumes,
    selectedResumeId,
    setSelectedResumeId,
    uploadResumeFile,
    deleteResumeById,
    extractResumeText,
    jobs,
    selectedJobId,
    setSelectedJobId,
    createCustomJob,
    jobDescription,
    setJobDescription,
    analyses,
    latestAnalysis,
    activeAnalysisId,
    selectAnalysisById,
    executeAnalysis,
    roadmapSteps,
    completedStepIds,
    roadmapProgressPct,
    generateRoadmapForSelection,
    toggleRoadmapStep,
    updateRoadmapStepStatus,
    interviewQuestions,
    interviewJobTitle,
    interviewJobId,
    interviewAnswers,
    interviewEvaluations,
    interviewHistory,
    generateInterviewSession,
    setInterviewAnswer,
    submitInterviewQuestionAnswer,
    restartInterview,
    progressSummary,
    activities,
    registerAccount,
    signIn,
    signOut,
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
