'use client';

import React, { useState, useRef, useEffect } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  Menu,
  ChevronDown,
  Settings,
  LogOut,
  LogIn,
  UserPlus,
  Layers,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { cognifyApi } from '@/lib/api';

interface TopNavProps {
  onMenuClick: () => void;
}

export function TopNav({ onMenuClick }: TopNavProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, isAuthenticated, logout } = useAuth();
  const [profileOpen, setProfileOpen] = useState(false);
  const [dueCount, setDueCount] = useState<number>(0);

  const profileRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isAuthenticated) return;
    cognifyApi.getDueFlashcards().then((cards) => setDueCount(cards.length)).catch(() => {});
  }, [isAuthenticated]);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (profileRef.current && !profileRef.current.contains(event.target as Node)) {
        setProfileOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const getPageTitle = () => {
    if (pathname === '/' || pathname === '/dashboard') return 'Dashboard';
    if (pathname.startsWith('/documents')) return 'Documents';
    if (pathname.startsWith('/youtube')) return 'YouTube notes';
    if (pathname.startsWith('/chat')) return 'Study chat';
    if (pathname.startsWith('/quizzes')) return 'Quizzes & flashcards';
    if (pathname.startsWith('/progress')) return 'Progress';
    if (pathname.startsWith('/settings')) return 'Settings';
    return 'Cognify AI';
  };

  const initials = user?.full_name
    ? user.full_name
        .split(' ')
        .map((n) => n[0])
        .slice(0, 2)
        .join('')
        .toUpperCase()
    : 'U';

  return (
    <header className="sticky top-0 z-30 h-16 bg-white/95 backdrop-blur-xs border-b border-neutral-200/80 px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onMenuClick}
          className="p-2 -ml-2 text-neutral-500 hover:text-neutral-900 hover:bg-neutral-100 rounded-lg lg:hidden focus-ring transition-colors duration-150"
          aria-label="Open navigation menu"
        >
          <Menu className="w-4 h-4" strokeWidth={1.5} />
        </button>

        <span className="text-sm font-medium text-neutral-900 truncate">
          {getPageTitle()}
        </span>
      </div>

      <div className="flex items-center gap-3">
        {dueCount > 0 && (
          <Link
            href="/quizzes"
            className="hidden sm:inline-flex items-center gap-2 h-8 px-3 text-xs font-medium text-neutral-700 bg-neutral-100 hover:bg-neutral-200/70 rounded-lg transition-colors duration-150 focus-ring tabular-nums"
          >
            <Layers className="w-3.5 h-3.5 text-blue-600" strokeWidth={1.5} />
            <span>{dueCount} due for review</span>
          </Link>
        )}

        {isAuthenticated && user ? (
          <div className="relative" ref={profileRef}>
            <button
              type="button"
              onClick={() => setProfileOpen(!profileOpen)}
              className="flex items-center gap-2 h-9 px-2 rounded-lg hover:bg-neutral-100 transition-colors duration-150 focus-ring"
              aria-expanded={profileOpen}
              aria-haspopup="menu"
            >
              <div className="w-7 h-7 rounded-full bg-neutral-900 text-white text-xs font-medium flex items-center justify-center">
                {initials}
              </div>
              <span className="hidden sm:inline text-sm font-medium text-neutral-700 max-w-[140px] truncate">
                {user.full_name}
              </span>
              <ChevronDown className="w-4 h-4 text-neutral-400" strokeWidth={1.5} />
            </button>

            {profileOpen && (
              <div
                role="menu"
                className="absolute right-0 mt-2 w-56 bg-white border border-neutral-200 rounded-xl shadow-[0_8px_24px_rgba(0,0,0,0.06)] py-1.5 z-50"
              >
                <div className="px-3.5 py-2 border-b border-neutral-100">
                  <p className="text-sm font-medium text-neutral-900 truncate">{user.full_name}</p>
                  <p className="text-xs text-neutral-500 truncate">{user.email}</p>
                </div>
                <Link
                  href="/settings"
                  role="menuitem"
                  onClick={() => setProfileOpen(false)}
                  className="flex items-center gap-2.5 px-3.5 py-2 text-sm text-neutral-700 hover:bg-neutral-50 transition-colors duration-150"
                >
                  <Settings className="w-4 h-4 text-neutral-500" strokeWidth={1.5} />
                  <span>Settings &amp; profile</span>
                </Link>
                <button
                  type="button"
                  role="menuitem"
                  onClick={async () => {
                    setProfileOpen(false);
                    await logout();
                    router.replace('/login');
                  }}
                  className="w-full flex items-center gap-2.5 px-3.5 py-2 text-sm text-rose-600 hover:bg-rose-50 transition-colors duration-150 text-left"
                >
                  <LogOut className="w-4 h-4" strokeWidth={1.5} />
                  <span>Sign out</span>
                </button>
              </div>
            )}
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <Link
              href="/login"
              className="inline-flex items-center gap-1.5 h-9 px-3 text-sm font-medium text-neutral-700 hover:text-neutral-900 hover:bg-neutral-100 rounded-lg transition-colors duration-150 focus-ring"
            >
              <LogIn className="w-4 h-4" strokeWidth={1.5} />
              <span>Sign in</span>
            </Link>
            <Link
              href="/register"
              className="inline-flex items-center gap-1.5 h-9 px-3.5 text-sm font-medium text-white bg-neutral-900 hover:bg-neutral-800 rounded-lg transition-colors duration-150 focus-ring"
            >
              <UserPlus className="w-4 h-4" strokeWidth={1.5} />
              <span>Get started</span>
            </Link>
          </div>
        )}
      </div>
    </header>
  );
}
