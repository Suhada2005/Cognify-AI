import React from 'react';

interface PageHeaderProps {
  title: string;
  description?: string;
  actions?: React.ReactNode;
  className?: string;
}

export function PageHeader({ title, description, actions, className = '' }: PageHeaderProps) {
  return (
    <div className={`flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-neutral-200/80 ${className}`}>
      <div className="min-w-0">
        <h1 className="text-2xl sm:text-[28px] font-medium text-neutral-900 tracking-[-0.015em] leading-[1.2]">
          {title}
        </h1>
        {description && (
          <p className="text-sm text-neutral-600 mt-1.5 max-w-2xl leading-relaxed">
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex items-center gap-3 shrink-0">{actions}</div>}
    </div>
  );
}
