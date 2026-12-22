'use client';

import React from 'react';
import Link from 'next/link';
import { UploadCloud, MessageSquare, HelpCircle, ArrowRight } from 'lucide-react';
import { Youtube } from '@/components/common/YoutubeIcon';

interface QuickActionCardProps {
  id: string;
  title: string;
  description: string;
  href: string;
  iconType: 'upload' | 'youtube' | 'chat' | 'quiz';
  actionText: string;
  badgeText?: string;
}

export function QuickActionCard({
  title,
  description,
  href,
  iconType,
  actionText,
  badgeText,
}: QuickActionCardProps) {
  const icons = {
    upload: UploadCloud,
    youtube: Youtube,
    chat: MessageSquare,
    quiz: HelpCircle,
  };

  const iconColors = {
    upload: 'bg-blue-50 text-blue-600 border-blue-200/60 group-hover:bg-blue-600 group-hover:text-white',
    youtube: 'bg-red-50 text-red-600 border-red-200/60 group-hover:bg-red-600 group-hover:text-white',
    chat: 'bg-indigo-50 text-indigo-600 border-indigo-200/60 group-hover:bg-indigo-600 group-hover:text-white',
    quiz: 'bg-emerald-50 text-emerald-600 border-emerald-200/60 group-hover:bg-emerald-600 group-hover:text-white',
  };

  const IconComponent = icons[iconType];

  return (
    <Link
      href={href}
      className="group relative flex flex-col justify-between p-5 bg-white rounded-xl border border-slate-200 shadow-2xs hover:shadow-md hover:border-slate-300 transition-all duration-200"
    >
      <div>
        <div className="flex items-center justify-between mb-4">
          <div
            className={`w-11 h-11 rounded-xl flex items-center justify-center border transition-colors duration-200 ${iconColors[iconType]}`}
          >
            <IconComponent className="w-5 h-5" />
          </div>
          {badgeText && (
            <span className="text-[11px] font-semibold text-blue-700 bg-blue-50 border border-blue-200/60 px-2 py-0.5 rounded-full">
              {badgeText}
            </span>
          )}
        </div>
        <h3 className="text-base font-semibold text-slate-900 group-hover:text-blue-600 transition-colors">
          {title}
        </h3>
        <p className="text-xs text-slate-500 mt-1.5 leading-relaxed line-clamp-2">
          {description}
        </p>
      </div>

      <div className="mt-5 pt-3 border-t border-slate-100 flex items-center text-xs font-semibold text-blue-600 group-hover:text-blue-700">
        <span>{actionText}</span>
        <ArrowRight className="w-3.5 h-3.5 ml-1.5 transform group-hover:translate-x-1 transition-transform" />
      </div>
    </Link>
  );
}
