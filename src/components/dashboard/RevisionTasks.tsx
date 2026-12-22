'use client';

import React, { useState } from 'react';
import { Clock, Plus, CheckCircle2, Circle } from 'lucide-react';
import { RevisionTaskItem } from '@/types';

interface RevisionTasksProps {
  initialTasks: RevisionTaskItem[];
}

export function RevisionTasks({ initialTasks }: RevisionTasksProps) {
  const [tasks, setTasks] = useState<RevisionTaskItem[]>(initialTasks);
  const [showAddForm, setShowAddForm] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newSubject, setNewSubject] = useState('');

  const toggleTask = (id: string) => {
    setTasks((prev) =>
      prev.map((t) => (t.id === id ? { ...t, completed: !t.completed } : t))
    );
  };

  const handleAddTask = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;

    const newTask: RevisionTaskItem = {
      id: `task-${Date.now()}`,
      title: newTitle.trim(),
      subject: newSubject.trim() || 'General Study',
      dueDate: 'Today',
      priority: 'medium',
      completed: false,
      estimatedMinutes: 20,
    };

    setTasks([newTask, ...tasks]);
    setNewTitle('');
    setNewSubject('');
    setShowAddForm(false);
  };

  const completedCount = tasks.filter((t) => t.completed).length;

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-2xs p-5">
      <div className="flex items-center justify-between pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-base font-semibold text-slate-900 tracking-tight">
              Revision & Spaced Repetition Tasks
            </h2>
            <span className="text-[11px] font-semibold text-blue-700 bg-blue-50 px-2 py-0.5 rounded-full border border-blue-200/60">
              {completedCount}/{tasks.length} Completed
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Personalized recall schedule based on your study materials
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowAddForm(!showAddForm)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add Task</span>
        </button>
      </div>

      {/* Add Task Quick Form */}
      {showAddForm && (
        <form onSubmit={handleAddTask} className="p-3 my-3 bg-slate-50 rounded-lg border border-slate-200 space-y-2">
          <div className="flex gap-2">
            <input
              type="text"
              placeholder="Task name (e.g. Review Organic Chemistry Mechanism)"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              className="flex-1 px-3 py-1.5 text-xs bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-1 focus:ring-blue-500"
              autoFocus
            />
            <input
              type="text"
              placeholder="Subject (e.g. Chem)"
              value={newSubject}
              onChange={(e) => setNewSubject(e.target.value)}
              className="w-32 px-3 py-1.5 text-xs bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowAddForm(false)}
              className="px-2.5 py-1 text-xs text-slate-600 hover:text-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-3 py-1 text-xs font-semibold bg-blue-600 text-white rounded-md hover:bg-blue-700"
            >
              Save Task
            </button>
          </div>
        </form>
      )}

      {/* Tasks List */}
      <div className="mt-3 divide-y divide-slate-100">
        {tasks.map((task) => {
          const priorityColor =
            task.priority === 'high'
              ? 'text-rose-600 bg-rose-50 border-rose-200'
              : task.priority === 'medium'
              ? 'text-amber-600 bg-amber-50 border-amber-200'
              : 'text-slate-600 bg-slate-100 border-slate-200';

          return (
            <div
              key={task.id}
              onClick={() => toggleTask(task.id)}
              className="py-3 flex items-start justify-between gap-3 group cursor-pointer hover:bg-slate-50/60 -mx-2 px-2 rounded-lg transition-colors"
            >
              <div className="flex items-start gap-3 min-w-0">
                <button
                  type="button"
                  className="mt-0.5 text-slate-400 group-hover:text-blue-600 transition-colors focus:outline-none"
                  aria-label={task.completed ? 'Mark incomplete' : 'Mark complete'}
                >
                  {task.completed ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-600 fill-emerald-50" />
                  ) : (
                    <Circle className="w-5 h-5" />
                  )}
                </button>

                <div className="min-w-0">
                  <p
                    className={`text-sm font-medium transition-colors ${
                      task.completed
                        ? 'line-through text-slate-400'
                        : 'text-slate-800 group-hover:text-slate-900'
                    }`}
                  >
                    {task.title}
                  </p>
                  <div className="flex items-center gap-2 text-[11px] text-slate-600 mt-0.5">
                    <span className="font-medium text-slate-600">{task.subject}</span>
                    <span>•</span>
                    <span className="flex items-center gap-1">
                      <Clock className="w-3 h-3 text-slate-400" />
                      {task.estimatedMinutes} mins
                    </span>
                    <span>•</span>
                    <span>Due: {task.dueDate}</span>
                  </div>
                </div>
              </div>

              <span
                className={`text-[10px] font-semibold uppercase px-2 py-0.5 rounded-full border shrink-0 ${priorityColor}`}
              >
                {task.priority}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
