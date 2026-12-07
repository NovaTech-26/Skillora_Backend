import { Loader2 } from 'lucide-react';
import { WorkspaceShell } from './components/WorkspaceShell';
import { SkilloraProvider, useSkillora } from './context/SkilloraContext';
import { AnalyzePage } from './pages/AnalyzePage';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { InterviewPracticePage } from './pages/InterviewPracticePage';
import { LandingPage } from './pages/LandingPage';
import { LearningRoadmapPage } from './pages/LearningRoadmapPage';
import { ProfilePage } from './pages/ProfilePage';
import { ReadinessScorePage } from './pages/ReadinessScorePage';
import { ResultsPage } from './pages/ResultsPage';
import { SkillAnalysisPage } from './pages/SkillAnalysisPage';

function SkilloraRouter() {
  const { view, auth, authInitializing } = useSkillora();

  if (view === 'landing') {
    return <LandingPage />;
  }

  if (authInitializing && view !== 'auth') {
    return (
      <div className="min-h-screen bg-[#FAF8F3] dark:bg-[#0C0B09] text-[#171512] dark:text-[#F7F4ED] flex flex-col items-center justify-center gap-3 px-4">
        <Loader2 className="h-7 w-7 text-[#D99B0E] dark:text-[#F5B82E] animate-spin" aria-hidden="true" />
        <p className="text-sm font-medium text-[#5C5549] dark:text-[#B5AEA1]">
          Verifying your Skillora session…
        </p>
      </div>
    );
  }

  if (view === 'auth' || !auth?.isAuthenticated) {
    return <AuthPage />;
  }

  return (
    <WorkspaceShell>
      {view === 'onboarding' && <ProfilePage isOnboarding />}
      {view === 'profile' && <ProfilePage />}
      {view === 'dashboard' && <DashboardPage />}
      {view === 'analyze' && <AnalyzePage />}
      {view === 'results' && <ResultsPage />}
      {view === 'readiness' && <ReadinessScorePage />}
      {view === 'skills' && <SkillAnalysisPage />}
      {view === 'roadmap' && <LearningRoadmapPage />}
      {view === 'interview' && <InterviewPracticePage />}
    </WorkspaceShell>
  );
}

export default function App() {
  return (
    <SkilloraProvider>
      <SkilloraRouter />
    </SkilloraProvider>
  );
}
