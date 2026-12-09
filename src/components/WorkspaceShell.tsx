import React, { useState } from 'react';
import {
  BarChart3,
  BookOpen,
  Compass,
  FileSearch,
  Gauge,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  User,
  X,
} from 'lucide-react';
import { useSkillora } from '../context/SkilloraContext';
import type { AppView } from '../types/skillora';
import { BrandLogo } from './BrandLogo';
import { ThemeToggle } from './ThemeToggle';

const AVATAR_URL = '/src/assets/images/avatar_student_profile_1795780498215.jpg';

interface NavItem {
  id: AppView;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const WORKSPACE_NAV: NavItem[] = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'analyze', label: 'New Analysis', icon: FileSearch },
  { id: 'results', label: 'Analysis Results', icon: Compass },
  { id: 'readiness', label: 'Readiness Score', icon: Gauge },
  { id: 'skills', label: 'Skill Analysis', icon: BarChart3 },
  { id: 'roadmap', label: 'Learning Roadmap', icon: BookOpen },
  { id: 'interview', label: 'Interview Practice', icon: MessageSquare },
  { id: 'profile', label: 'Profile', icon: User },
];

const VIEW_TITLES: Record<AppView, string> = {
  landing: 'Home',
  auth: 'Sign In',
  onboarding: 'Profile Onboarding',
  dashboard: 'Dashboard',
  analyze: 'Resume & Role Analysis',
  results: 'Analysis Results',
  readiness: 'Readiness Score',
  skills: 'Skill Analysis',
  roadmap: 'Learning Roadmap',
  interview: 'Interview Practice',
  profile: 'Profile & Target Role',
};

export function WorkspaceShell({ children }: { children: React.ReactNode }) {
  const { view, navigate, profile, auth, signOut } = useSkillora();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [avatarFailed, setAvatarFailed] = useState(false);

  const displayName = profile.fullName || auth?.userName || 'Student';
  const initials = displayName
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((n) => n[0]?.toUpperCase())
    .join('') || 'SK';

  const handleNav = (id: AppView) => {
    setMobileMenuOpen(false);
    navigate(id);
  };

  return (
    <div className="min-h-screen flex bg-[#FAF8F3] dark:bg-[#0C0B09] text-[#171512] dark:text-[#F7F4ED]">
      {/* Desktop Sidebar */}
      <aside
        aria-label="Workspace navigation"
        className="hidden lg:flex lg:w-[252px] lg:flex-col lg:fixed lg:inset-y-0 border-r border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#12100D]"
      >
        <div className="h-16 px-6 flex items-center border-b border-[#E4DDD0] dark:border-[#29241D]">
          <BrandLogo onClick={() => handleNav('landing')} />
        </div>

        <nav className="flex-1 px-3 py-5 space-y-1 overflow-y-auto">
          {WORKSPACE_NAV.map((item) => {
            const Icon = item.icon;
            const active =
              view === item.id || (item.id === 'profile' && view === 'onboarding');
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNav(item.id)}
                aria-current={active ? 'page' : undefined}
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors duration-150 cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D99B0E] dark:focus-visible:ring-[#F5B82E] ${
                  active
                    ? 'bg-[#F5B82E]/18 dark:bg-[#F5B82E]/14 text-[#8C5E00] dark:text-[#F5B82E] font-semibold'
                    : 'text-[#5C5549] dark:text-[#B5AEA1] hover:text-[#171512] dark:hover:text-[#F7F4ED] hover:bg-[#F3EFE6] dark:hover:bg-[#1B1813]'
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    active ? 'text-[#8C5E00] dark:text-[#F5B82E]' : 'opacity-75'
                  }`}
                />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[#E4DDD0] dark:border-[#29241D] space-y-3">
          <div className="px-2 py-1.5">
            <p className="text-xs text-[#787062] dark:text-[#8C8578]">Active Target Role</p>
            <p className="text-sm font-semibold text-[#171512] dark:text-[#F7F4ED] truncate mt-0.5">
              {profile.targetRole}
            </p>
          </div>
          <button
            type="button"
            onClick={() => void signOut()}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium text-[#5C5549] dark:text-[#B5AEA1] hover:text-[#171512] dark:hover:text-[#F7F4ED] hover:bg-[#F3EFE6] dark:hover:bg-[#1B1813] transition-colors cursor-pointer"
          >
            <LogOut className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {/* Mobile Drawer Overlay */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-50 lg:hidden flex"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation menu"
        >
          <button
            type="button"
            aria-label="Close navigation menu"
            onClick={() => setMobileMenuOpen(false)}
            className="fixed inset-0 bg-black/60 backdrop-blur-[1px]"
          />
          <div className="relative z-10 w-72 max-w-[82vw] flex flex-col bg-[#FFFFFF] dark:bg-[#12100D] border-r border-[#E4DDD0] dark:border-[#29241D] h-full">
            <div className="h-16 px-5 flex items-center justify-between border-b border-[#E4DDD0] dark:border-[#29241D]">
              <BrandLogo onClick={() => handleNav('landing')} size="sm" />
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close menu"
                className="h-10 w-10 inline-flex items-center justify-center rounded-lg text-[#5C5549] dark:text-[#B5AEA1] hover:bg-[#F3EFE6] dark:hover:bg-[#1B1813]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
              {WORKSPACE_NAV.map((item) => {
                const Icon = item.icon;
                const active =
                  view === item.id || (item.id === 'profile' && view === 'onboarding');
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleNav(item.id)}
                    aria-current={active ? 'page' : undefined}
                    className={`w-full flex items-center gap-3 px-3.5 py-3 rounded-lg text-sm font-medium transition-colors ${
                      active
                        ? 'bg-[#F5B82E]/18 dark:bg-[#F5B82E]/14 text-[#8C5E00] dark:text-[#F5B82E] font-semibold'
                        : 'text-[#5C5549] dark:text-[#B5AEA1] hover:bg-[#F3EFE6] dark:hover:bg-[#1B1813]'
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>
            <div className="p-4 border-t border-[#E4DDD0] dark:border-[#29241D]">
              <button
                type="button"
                onClick={() => {
                  setMobileMenuOpen(false);
                  void signOut();
                }}
                className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-medium text-[#5C5549] dark:text-[#B5AEA1] hover:bg-[#F3EFE6] dark:hover:bg-[#1B1813]"
              >
                <LogOut className="h-4 w-4 shrink-0" />
                <span>Sign Out</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-[252px] flex flex-col min-w-0">
        <header className="sticky top-0 z-30 h-16 px-4 sm:px-8 flex items-center justify-between gap-4 border-b border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3]/95 dark:bg-[#0C0B09]/95 backdrop-blur-sm">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden h-10 w-10 inline-flex items-center justify-center rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-[#171512] dark:text-[#F7F4ED] shrink-0"
            >
              <Menu className="h-5 w-5" />
            </button>
            <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-sm min-w-0">
              <button
                type="button"
                onClick={() => handleNav('dashboard')}
                className="text-[#787062] dark:text-[#8C8578] hover:text-[#171512] dark:hover:text-[#F7F4ED] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                Skillora
              </button>
              <span className="text-[#787062] dark:text-[#8C8578]" aria-hidden="true">
                /
              </span>
              <span className="font-semibold text-[#171512] dark:text-[#F7F4ED] truncate">
                {VIEW_TITLES[view]}
              </span>
            </nav>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <ThemeToggle />
            <button
              type="button"
              onClick={() => handleNav('profile')}
              aria-label={`Open profile for ${displayName}`}
              className="inline-flex items-center gap-2.5 h-10 pl-1.5 pr-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] hover:border-[#D99B0E] dark:hover:border-[#F5B82E]/60 transition-colors cursor-pointer shrink-0"
            >
              {!avatarFailed ? (
                <img
                  src={AVATAR_URL}
                  alt={displayName}
                  referrerPolicy="no-referrer"
                  onError={() => setAvatarFailed(true)}
                  className="h-7 w-7 rounded-md object-cover shrink-0"
                />
              ) : (
                <span className="h-7 w-7 rounded-md bg-[#F5B82E]/20 text-[#8C5E00] dark:text-[#F5B82E] text-xs font-semibold inline-flex items-center justify-center shrink-0">
                  {initials}
                </span>
              )}
              <span className="hidden sm:inline text-xs font-medium text-[#171512] dark:text-[#F7F4ED] max-w-[120px] truncate">
                {displayName}
              </span>
            </button>
          </div>
        </header>

        <main className="flex-1 w-full max-w-[1200px] mx-auto px-4 sm:px-8 py-7 sm:py-9">
          {children}
        </main>
      </div>
    </div>
  );
}
