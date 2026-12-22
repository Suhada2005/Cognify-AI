'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  LayoutDashboard,
  FileText,
  MessageSquare,
  HelpCircle,
  TrendingUp,
  Settings,
  BookOpen,
  X,
} from 'lucide-react';
import { Youtube } from '@/components/common/YoutubeIcon';

interface SidebarProps {
  mobileOpen: boolean;
  setMobileOpen: (open: boolean) => void;
}

export const navigationGroups = [
  {
    label: 'Workspace',
    items: [
      { name: 'Dashboard', href: '/dashboard', icon: LayoutDashboard },
      { name: 'Documents', href: '/documents', icon: FileText },
      { name: 'YouTube notes', href: '/youtube', icon: Youtube },
      { name: 'Study chat', href: '/chat', icon: MessageSquare },
      { name: 'Quizzes & flashcards', href: '/quizzes', icon: HelpCircle },
      { name: 'Progress', href: '/progress', icon: TrendingUp },
    ],
  },
  {
    label: 'Account',
    items: [
      { name: 'Settings', href: '/settings', icon: Settings },
    ],
  },
];

export function Sidebar({ mobileOpen, setMobileOpen }: SidebarProps) {
  const pathname = usePathname();

  const isLinkActive = (href: string) => {
    if (href === '/dashboard') {
      return pathname === '/' || pathname === '/dashboard';
    }
    return pathname.startsWith(href);
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-neutral-900/35 backdrop-blur-xs lg:hidden transition-opacity duration-150"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 w-64 bg-white border-r border-neutral-200/80 flex flex-col transition-transform duration-200 ease-out lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
        aria-label="Sidebar"
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-neutral-200/70">
          <Link
            href="/dashboard"
            className="flex items-center gap-2.5 px-2 py-1.5 rounded-lg focus-ring"
            onClick={() => setMobileOpen(false)}
          >
            <div className="w-7 h-7 rounded-md bg-neutral-900 text-white flex items-center justify-center">
              <BookOpen className="w-4 h-4" strokeWidth={1.5} />
            </div>
            <span className="font-medium text-neutral-900 text-[15px] tracking-tight">
              Cognify AI
            </span>
          </Link>

          <button
            type="button"
            className="p-1.5 text-neutral-500 hover:text-neutral-900 hover:bg-neutral-100 rounded-lg lg:hidden focus-ring transition-colors duration-150"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation sidebar"
          >
            <X className="w-4 h-4" strokeWidth={1.5} />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-6 overflow-y-auto" aria-label="Main Navigation">
          {navigationGroups.map((group) => (
            <div key={group.label} className="space-y-1">
              <div className="px-3 pb-1 text-xs font-medium text-neutral-500">
                {group.label}
              </div>
              {group.items.map((item) => {
                const active = isLinkActive(item.href);
                const Icon = item.icon;
                return (
                  <Link
                    key={item.name}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    aria-current={active ? 'page' : undefined}
                    className={`group flex items-center gap-2.5 h-9 px-3 rounded-lg text-sm transition-colors duration-150 focus-ring ${
                      active
                        ? 'bg-neutral-100 text-neutral-900 font-medium'
                        : 'text-neutral-600 font-normal hover:text-neutral-900 hover:bg-neutral-50'
                    }`}
                  >
                    <span className="w-4 flex items-center justify-center shrink-0">
                      <Icon
                        className={`w-4 h-4 transition-colors duration-150 ${
                          active ? 'text-blue-600' : 'text-neutral-500 group-hover:text-neutral-700'
                        }`}
                        strokeWidth={1.5}
                      />
                    </span>
                    <span className="truncate">{item.name}</span>
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="p-4 border-t border-neutral-200/70">
          <p className="text-xs font-medium text-neutral-700">Study workspace</p>
          <p className="text-xs text-neutral-500 mt-0.5">
            PDFs, transcripts &amp; recall
          </p>
        </div>
      </aside>
    </>
  );
}
