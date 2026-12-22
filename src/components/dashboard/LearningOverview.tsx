'use client';

import React from 'react';
import { Clock, FileText, Award, TrendingUp, Info } from 'lucide-react';
import { MetricCardData } from '@/types';

interface LearningOverviewProps {
  metrics: MetricCardData[];
}

export function LearningOverview({ metrics }: LearningOverviewProps) {
  const iconMap = {
    Clock: Clock,
    FileText: FileText,
    Award: Award,
    TrendingUp: TrendingUp,
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <h2 className="text-base font-semibold text-slate-900 tracking-tight">
            Learning Overview
          </h2>
          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-amber-700 bg-amber-50 border border-amber-200/80 px-2 py-0.5 rounded-full">
            <Info className="w-3 h-3 text-amber-600" /> Demo Sample Data
          </span>
        </div>
        <span className="text-xs text-slate-600 hidden sm:inline">
          Metrics reflect demo session activity
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {metrics.map((metric) => {
          const Icon = iconMap[metric.iconName];
          return (
            <div
              key={metric.id}
              className="bg-white rounded-xl border border-slate-200 p-5 shadow-2xs hover:border-slate-300 transition-colors"
            >
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-medium text-slate-600">{metric.label}</span>
                <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-2xl font-bold text-slate-900 tracking-tight">
                  {metric.value}
                </span>
              </div>
              <div className="mt-2.5 pt-2.5 border-t border-slate-100 flex items-center justify-between text-[11px]">
                <span className="text-emerald-600 font-medium">{metric.change}</span>
                <span className="text-slate-600 font-mono text-[10px]">DEMO</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
