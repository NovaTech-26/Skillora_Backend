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
  const { view } = useSkillora();

  if (view === 'landing') {
    return <LandingPage />;
  }

  if (view === 'auth') {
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
