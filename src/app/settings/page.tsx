'use client';

import React, { useState, useEffect } from 'react';
import { AppShell } from '@/components/layout/AppShell';
import { PageHeader } from '@/components/common/PageHeader';
import { cognifyApi, HealthCheckResponse, AIStatusResponse } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import {
  User,
  Sliders,
  Bell,
  Server,
  Save,
  CheckCircle2,
  AlertTriangle,
  Sparkles,
  RefreshCw,
} from 'lucide-react';

export default function SettingsPage() {
  const { user, isAuthenticated, updateProfile } = useAuth();
  const [activeTab, setActiveTab] = useState<'profile' | 'ai' | 'preferences' | 'notifications' | 'backend'>('profile');

  // Profile Form State (derived from authenticated user when available)
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  const [institutionDraft, setInstitutionDraft] = useState<string | null>(null);
  const [majorDraft, setMajorDraft] = useState<string | null>(null);

  const name = nameDraft ?? (user ? user.full_name : '');
  const email = user ? user.email : '';
  const institution = institutionDraft ?? (user ? user.institution || '' : '');
  const major = majorDraft ?? (user ? user.major || '' : '');

  // Preferences State
  const [targetMinutes, setTargetMinutes] = useState(45);
  const [defaultDifficulty, setDefaultDifficulty] = useState<'Easy' | 'Medium' | 'Hard'>('Medium');
  const [spacedRepetition, setSpacedRepetition] = useState(true);

  // Notifications State
  const [emailNotifs, setEmailNotifs] = useState(true);
  const [studyReminders, setStudyReminders] = useState(true);

  // Backend / System Status State
  const [healthInfo, setHealthInfo] = useState<HealthCheckResponse | null>(null);
  const [healthChecked, setHealthChecked] = useState(false);
  const [isRefreshingStatus, setIsRefreshingStatus] = useState(false);
  const [aiStatusInfo, setAiStatusInfo] = useState<AIStatusResponse | null>(null);
  const [selectedProvider, setSelectedProvider] = useState<'gemini' | 'openai'>('gemini');
  const [isSwitchingProvider, setIsSwitchingProvider] = useState(false);
  const [providerError, setProviderError] = useState<string | null>(null);
  const [providerSuccess, setProviderSuccess] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  const loadSystemStatus = async () => {
    setIsRefreshingStatus(true);
    try {
      const [healthRes, aiRes] = await Promise.all([
        cognifyApi.checkHealth().catch(() => null),
        cognifyApi.getAIStatus().catch(() => null),
      ]);
      setHealthInfo(healthRes);
      setHealthChecked(true);
      if (aiRes) {
        setAiStatusInfo(aiRes);
        if (aiRes.message === 'Backend AI status endpoint unreachable.') {
          setProviderError('Unable to reach backend AI status. Displayed provider is a fallback until the backend responds.');
        } else if (aiRes.provider === 'openai' || aiRes.provider === 'gemini') {
          setProviderError(null);
          setSelectedProvider(aiRes.provider);
        }
      }
    } finally {
      setIsRefreshingStatus(false);
    }
  };

  useEffect(() => {
    cognifyApi
      .checkHealth()
      .then((res) => {
        setHealthInfo(res);
        setHealthChecked(true);
      })
      .catch(() => {
        setHealthInfo(null);
        setHealthChecked(true);
      });
    cognifyApi
      .getAIStatus()
      .then((info) => {
        setAiStatusInfo(info);
        if (info.message === 'Backend AI status endpoint unreachable.') {
          setProviderError('Unable to reach backend AI status. Displayed provider is a fallback until the backend responds.');
        } else if (info.provider === 'openai' || info.provider === 'gemini') {
          setSelectedProvider(info.provider);
        }
      })
      .catch(() => {});
  }, []);

  const handleSwitchProvider = async (targetProvider: 'gemini' | 'openai') => {
    setProviderError(null);
    setProviderSuccess(null);
    setIsSwitchingProvider(true);
    try {
      const updated = await cognifyApi.setAIProvider(targetProvider);
      setAiStatusInfo(updated);
      setSelectedProvider(targetProvider);
      setProviderSuccess(`Active AI provider switched to ${updated.provider === 'gemini' ? 'Google Gemini' : 'OpenAI'} (${updated.model}).`);
      setTimeout(() => setProviderSuccess(null), 4000);
    } catch (err: unknown) {
      setProviderError(err instanceof Error ? err.message : 'Failed to switch AI provider.');
    } finally {
      setIsSwitchingProvider(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(null);
    setSaveSuccess(false);
    setIsSaving(true);
    try {
      if (isAuthenticated && activeTab === 'profile') {
        await updateProfile({
          full_name: name.trim(),
          institution: institution.trim(),
          major: major.trim(),
        });
        setNameDraft(null);
        setInstitutionDraft(null);
        setMajorDraft(null);
      }
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err: unknown) {
      setSaveError(err instanceof Error ? err.message : 'Failed to save changes.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-4xl space-y-6">
        <PageHeader
          title="Settings"
          description="Manage your profile, AI provider configuration, study preferences, and system status"
        />

        <div className="flex border-b border-neutral-200/80 gap-1 overflow-x-auto">
          <button
            type="button"
            onClick={() => setActiveTab('profile')}
            className={`px-3.5 py-2.5 text-xs font-medium transition-colors duration-150 flex items-center gap-2 border-b-2 whitespace-nowrap focus-ring ${
              activeTab === 'profile'
                ? 'border-blue-600 text-neutral-900'
                : 'border-transparent text-neutral-500 hover:text-neutral-900'
            }`}
          >
            <User className="w-4 h-4" strokeWidth={1.5} />
            <span>Profile</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('ai')}
            className={`px-3.5 py-2.5 text-xs font-medium transition-colors duration-150 flex items-center gap-2 border-b-2 whitespace-nowrap focus-ring ${
              activeTab === 'ai'
                ? 'border-blue-600 text-neutral-900'
                : 'border-transparent text-neutral-500 hover:text-neutral-900'
            }`}
          >
            <Sparkles className="w-4 h-4" strokeWidth={1.5} />
            <span>AI provider</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('preferences')}
            className={`px-3.5 py-2.5 text-xs font-medium transition-colors duration-150 flex items-center gap-2 border-b-2 whitespace-nowrap focus-ring ${
              activeTab === 'preferences'
                ? 'border-blue-600 text-neutral-900'
                : 'border-transparent text-neutral-500 hover:text-neutral-900'
            }`}
          >
            <Sliders className="w-4 h-4" strokeWidth={1.5} />
            <span>Study cadence</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('notifications')}
            className={`px-3.5 py-2.5 text-xs font-medium transition-colors duration-150 flex items-center gap-2 border-b-2 whitespace-nowrap focus-ring ${
              activeTab === 'notifications'
                ? 'border-blue-600 text-neutral-900'
                : 'border-transparent text-neutral-500 hover:text-neutral-900'
            }`}
          >
            <Bell className="w-4 h-4" strokeWidth={1.5} />
            <span>Notifications</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('backend')}
            className={`px-3.5 py-2.5 text-xs font-medium transition-colors duration-150 flex items-center gap-2 border-b-2 whitespace-nowrap focus-ring ${
              activeTab === 'backend'
                ? 'border-blue-600 text-neutral-900'
                : 'border-transparent text-neutral-500 hover:text-neutral-900'
            }`}
          >
            <Server className="w-4 h-4" strokeWidth={1.5} />
            <span>System &amp; API</span>
          </button>
        </div>

        {/* Tab: AI Provider */}
        {activeTab === 'ai' && (
          <div className="bg-white rounded-xl border border-neutral-200 p-6 sm:p-8 shadow-[0_1px_2px_rgba(0,0,0,0.03)] space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-neutral-100">
              <div>
                <h2 className="text-base font-medium text-neutral-900">AI Provider Configuration</h2>
                <p className="text-xs text-neutral-500 mt-1">
                  Select which AI provider generates your PDF summaries, study notes, YouTube notes, and study chat responses.
                </p>
              </div>

              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-blue-50 border border-blue-200 text-xs font-semibold text-blue-800 shrink-0">
                <Sparkles className="w-3.5 h-3.5 text-blue-600" />
                <span>
                  Active:{' '}
                  {aiStatusInfo?.provider === 'openai' ? 'OpenAI' : 'Google Gemini'} (
                  {aiStatusInfo?.model || (selectedProvider === 'openai' ? 'gpt-4o-mini' : 'gemini-3.5-flash-lite')})
                </span>
              </div>
            </div>

            {providerError && (
              <div className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
                  <span>{providerError}</span>
                </div>
                <button
                  type="button"
                  onClick={() => handleSwitchProvider(selectedProvider)}
                  className="px-2.5 py-1 rounded-md bg-rose-600 text-white font-semibold hover:bg-rose-700"
                >
                  Retry
                </button>
              </div>
            )}

            {providerSuccess && (
              <div className="flex items-center gap-2 p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-medium">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                <span>{providerSuccess}</span>
              </div>
            )}

            {/* Provider Dropdown Selector */}
            <div className="space-y-2">
              <label htmlFor="ai-provider-select" className="block text-xs font-semibold text-neutral-700">
                Select Active AI Provider
              </label>
              <div className="flex flex-col sm:flex-row gap-3">
                <select
                  id="ai-provider-select"
                  value={selectedProvider}
                  disabled={isSwitchingProvider}
                  onChange={(e) => handleSwitchProvider(e.target.value as 'gemini' | 'openai')}
                  className="flex-1 px-3.5 py-2.5 text-sm font-medium bg-white border border-neutral-300 rounded-xl text-neutral-900 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600 disabled:opacity-60"
                >
                  <option value="gemini">Google Gemini (Default)</option>
                  <option value="openai">OpenAI</option>
                </select>
              </div>
            </div>

            {/* Provider Status Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {(aiStatusInfo?.providers && aiStatusInfo.providers.length > 0
                ? aiStatusInfo.providers
                : [
                    { id: 'gemini', label: 'Google Gemini', model: 'gemini-3.5-flash-lite', is_configured: true },
                    { id: 'openai', label: 'OpenAI', model: 'gpt-4o-mini', is_configured: true },
                  ]
              ).map((p) => {
                const isSelected = aiStatusInfo?.provider === p.id || (!aiStatusInfo && p.id === selectedProvider);
                return (
                  <button
                    key={p.id}
                    type="button"
                    disabled={isSwitchingProvider}
                    onClick={() => handleSwitchProvider(p.id as 'gemini' | 'openai')}
                    className={`text-left p-4 rounded-xl border transition-colors ${
                      isSelected
                        ? 'border-blue-600 bg-blue-50/40 ring-1 ring-blue-600/20'
                        : 'border-neutral-200 bg-white hover:border-neutral-300 hover:bg-neutral-50/50'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-sm font-medium text-neutral-900">
                        {p.label} {p.id === 'gemini' && <span className="text-[11px] font-medium text-neutral-500">(Default)</span>}
                      </span>
                      {isSelected && (
                        <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-blue-600 text-white">
                          Selected
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-neutral-600 font-mono mb-2">Model: {p.model}</p>
                    <span
                      className={`inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-md ${
                        p.is_configured
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : 'bg-amber-50 text-amber-700 border border-amber-200'
                      }`}
                    >
                      {p.is_configured ? (
                        <>
                          <CheckCircle2 className="w-3 h-3" /> Key configured in backend/.env
                        </>
                      ) : (
                        <>
                          <AlertTriangle className="w-3 h-3" /> Missing key in backend/.env
                        </>
                      )}
                    </span>
                  </button>
                );
              })}
            </div>

            <div className="p-3.5 rounded-xl bg-neutral-50 border border-neutral-200 text-xs text-neutral-600">
              <strong className="text-neutral-800">Security Notice:</strong> API keys remain exclusively inside{' '}
              <code className="font-mono bg-neutral-200 px-1 rounded">backend/.env</code>. Keys are never sent to the browser,
              logged, or stored in localStorage. If a provider fails, Cognify AI will report the error rather than silently switching.
            </div>
          </div>
        )}

        {/* Tab 1: Profile */}
        {activeTab === 'profile' && (
          <form onSubmit={handleSave} className="bg-white rounded-xl border border-neutral-200 p-6 sm:p-8 shadow-[0_1px_2px_rgba(0,0,0,0.03)] space-y-5">
            <h2 className="text-base font-medium text-neutral-900">Personal & Academic Details</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-neutral-700 mb-1">Full Name</label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setNameDraft(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-neutral-50 border border-neutral-200 rounded-lg text-neutral-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-neutral-700 mb-1">Email Address</label>
                <input
                  type="email"
                  value={email}
                  readOnly
                  className="w-full px-3 py-2 text-sm bg-neutral-100 border border-neutral-200 rounded-lg text-neutral-600 cursor-not-allowed"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-neutral-700 mb-1">University / Institution</label>
                <input
                  type="text"
                  value={institution}
                  onChange={(e) => setInstitutionDraft(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-neutral-50 border border-neutral-200 rounded-lg text-neutral-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-neutral-700 mb-1">Major / Degree Program</label>
                <input
                  type="text"
                  value={major}
                  onChange={(e) => setMajorDraft(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-neutral-50 border border-neutral-200 rounded-lg text-neutral-900 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>
            </div>

            <div className="pt-4 border-t border-neutral-100 flex items-center justify-between gap-3">
              {saveError && (
                <span className="text-xs font-semibold text-rose-600 flex items-center gap-1">
                  <AlertTriangle className="w-4 h-4" /> {saveError}
                </span>
              )}
              {saveSuccess && (
                <span className="text-xs font-semibold text-emerald-600 flex items-center gap-1">
                  <CheckCircle2 className="w-4 h-4" /> Preferences saved successfully
                </span>
              )}
              <button
                type="submit"
                disabled={isSaving}
                className="ml-auto inline-flex items-center gap-2 px-4 py-2 bg-neutral-900 hover:bg-neutral-800 text-white text-xs font-medium rounded-lg transition-colors duration-150 disabled:opacity-60 focus-ring"
              >
                <Save className="w-3.5 h-3.5" strokeWidth={1.5} />
                <span>{isSaving ? 'Saving' : 'Save profile'}</span>
              </button>
            </div>
          </form>
        )}

        {/* Tab 2: Study Cadence */}
        {activeTab === 'preferences' && (
          <form onSubmit={handleSave} className="bg-white rounded-xl border border-neutral-200 p-6 sm:p-8 shadow-[0_1px_2px_rgba(0,0,0,0.03)] space-y-6">
            <div>
              <h2 className="text-base font-medium text-neutral-900">Study Cadence & Recall Strategy</h2>
              <p className="text-xs text-neutral-500 mt-0.5">
                Configure your daily learning targets and default test generation parameters.
              </p>
            </div>

            <div className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-neutral-700 mb-1">
                  Daily Study Goal: <strong className="text-blue-600">{targetMinutes} minutes/day</strong>
                </label>
                <input
                  type="range"
                  min="15"
                  max="180"
                  step="15"
                  value={targetMinutes}
                  onChange={(e) => setTargetMinutes(Number(e.target.value))}
                  className="w-full accent-blue-600"
                />
                <div className="flex justify-between text-[11px] text-neutral-400 mt-1">
                  <span>15 mins (Light)</span>
                  <span>90 mins (Standard)</span>
                  <span>180 mins (Intensive)</span>
                </div>
              </div>

              <div className="pt-3 border-t border-neutral-100">
                <label className="block text-xs font-semibold text-neutral-700 mb-2">
                  Default Quiz Difficulty
                </label>
                <div className="flex gap-3">
                  {(['Easy', 'Medium', 'Hard'] as const).map((diff) => (
                    <label
                      key={diff}
                      className={`flex-1 p-3 rounded-lg border cursor-pointer text-center text-xs font-medium transition-colors duration-150 ${
                        defaultDifficulty === diff
                          ? 'border-blue-600 bg-blue-50/60 text-neutral-900'
                          : 'border-neutral-200 bg-neutral-50 text-neutral-700 hover:bg-neutral-100'
                      }`}
                    >
                      <input
                        type="radio"
                        name="difficulty"
                        value={diff}
                        checked={defaultDifficulty === diff}
                        onChange={() => setDefaultDifficulty(diff)}
                        className="hidden"
                      />
                      <span>{diff}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="pt-3 border-t border-neutral-100 flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-neutral-800">Spaced Repetition Algorithm</p>
                  <p className="text-xs text-neutral-500">
                    Schedule automated flashcard reviews on day 1, 3, 7, and 14 following initial indexing.
                  </p>
                </div>
                <input
                  type="checkbox"
                  checked={spacedRepetition}
                  onChange={(e) => setSpacedRepetition(e.target.checked)}
                  className="w-4 h-4 text-blue-600 rounded"
                />
              </div>
            </div>

            <div className="pt-4 border-t border-neutral-100 flex justify-end">
              <button
                type="submit"
                className="inline-flex items-center gap-2 px-4 py-2 bg-neutral-900 hover:bg-neutral-800 text-white text-xs font-medium rounded-lg transition-colors duration-150 focus-ring"
              >
                <Save className="w-3.5 h-3.5" strokeWidth={1.5} />
                <span>Save cadence</span>
              </button>
            </div>
          </form>
        )}

        {/* Tab 3: Notifications */}
        {activeTab === 'notifications' && (
          <form onSubmit={handleSave} className="bg-white rounded-xl border border-neutral-200 p-6 sm:p-8 shadow-[0_1px_2px_rgba(0,0,0,0.03)] space-y-5">
            <h2 className="text-base font-medium text-neutral-900">Notification Preferences</h2>

            <div className="space-y-4">
              <div className="flex items-center justify-between p-3 rounded-xl bg-neutral-50 border border-neutral-200">
                <div>
                  <p className="text-xs font-semibold text-neutral-900">Email Digest Notifications</p>
                  <p className="text-xs text-neutral-500">Receive weekly summaries of completed quizzes and study goals.</p>
                </div>
                <input
                  type="checkbox"
                  checked={emailNotifs}
                  onChange={(e) => setEmailNotifs(e.target.checked)}
                  className="w-4 h-4 text-blue-600 rounded"
                />
              </div>

              <div className="flex items-center justify-between p-3 rounded-xl bg-neutral-50 border border-neutral-200">
                <div>
                  <p className="text-xs font-semibold text-neutral-900">Spaced Repetition Due Alerts</p>
                  <p className="text-xs text-neutral-500">Receive in-app cues when flashcard decks enter the forgetting decay curve.</p>
                </div>
                <input
                  type="checkbox"
                  checked={studyReminders}
                  onChange={(e) => setStudyReminders(e.target.checked)}
                  className="w-4 h-4 text-blue-600 rounded"
                />
              </div>
            </div>

            <div className="pt-4 border-t border-neutral-100 flex justify-end">
              <button
                type="submit"
                className="inline-flex items-center gap-2 px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-lg transition-colors shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
              >
                <Save className="w-3.5 h-3.5" />
                <span>Save Notification Settings</span>
              </button>
            </div>
          </form>
        )}

        {/* Tab 4: System Status */}
        {activeTab === 'backend' && (
          <div className="bg-white rounded-xl border border-neutral-200/80 p-6 sm:p-8 shadow-[0_1px_2px_rgba(0,0,0,0.03)] space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-neutral-100">
              <div>
                <h2 className="text-base font-medium text-neutral-900">
                  System status
                </h2>
                <p className="text-xs text-neutral-500 mt-1">
                  Live backend connectivity, database health, and active AI configuration
                </p>
              </div>

              <button
                type="button"
                onClick={loadSystemStatus}
                disabled={isRefreshingStatus}
                className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium text-neutral-700 bg-white hover:bg-neutral-50 border border-neutral-300 rounded-lg transition-colors duration-150 disabled:opacity-60 self-start sm:self-center focus-ring"
              >
                <RefreshCw
                  className={`w-3.5 h-3.5 text-neutral-500 ${isRefreshingStatus ? 'animate-spin' : ''}`}
                  strokeWidth={1.5}
                />
                <span>{isRefreshingStatus ? 'Refreshing' : 'Refresh status'}</span>
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {/* Backend Connection */}
              <div className="p-4 rounded-xl bg-neutral-50/80 border border-neutral-200/80 space-y-1.5">
                <p className="text-xs text-neutral-500">Backend service</p>
                <div className="flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      !healthChecked || isRefreshingStatus
                        ? 'bg-neutral-400'
                        : healthInfo?.status === 'ok'
                          ? 'bg-emerald-600'
                          : healthInfo?.status === 'degraded'
                            ? 'bg-amber-500'
                            : 'bg-rose-600'
                    }`}
                  />
                  <span className="text-sm font-medium text-neutral-900">
                    {!healthChecked || isRefreshingStatus
                      ? 'Checking'
                      : healthInfo?.status === 'ok'
                        ? 'Connected'
                        : healthInfo?.status === 'degraded'
                          ? 'Degraded'
                          : 'Unreachable'}
                  </span>
                </div>
                <p className="text-xs text-neutral-500">
                  {healthInfo?.version ? `Version ${healthInfo.version}` : 'Service status from live check'}
                </p>
              </div>

              {/* Database Status */}
              <div className="p-4 rounded-xl bg-neutral-50/80 border border-neutral-200/80 space-y-1.5">
                <p className="text-xs text-neutral-500">Database</p>
                <div className="flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      !healthChecked || isRefreshingStatus
                        ? 'bg-neutral-400'
                        : healthInfo?.database === true
                          ? 'bg-emerald-600'
                          : healthInfo?.database === false
                            ? 'bg-rose-600'
                            : 'bg-neutral-400'
                    }`}
                  />
                  <span className="text-sm font-medium text-neutral-900">
                    {!healthChecked || isRefreshingStatus
                      ? 'Checking'
                      : healthInfo?.database === true
                        ? 'Connected'
                        : healthInfo?.database === false
                          ? 'Disconnected'
                          : 'Unknown'}
                  </span>
                </div>
                <p className="text-xs text-neutral-500">
                  {healthInfo?.database_engine
                    ? `Engine: ${healthInfo.database_engine === 'postgresql' ? 'PostgreSQL' : healthInfo.database_engine}`
                    : 'Connection status unavailable'}
                </p>
              </div>

              {/* PDF & OCR Readiness */}
              <div className="p-4 rounded-xl bg-neutral-50/80 border border-neutral-200/80 space-y-1.5">
                <p className="text-xs text-neutral-500">Document processing</p>
                <div className="flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      !healthChecked || isRefreshingStatus
                        ? 'bg-neutral-400'
                        : healthInfo?.pymupdf_installed === true
                          ? 'bg-emerald-600'
                          : healthInfo?.pymupdf_installed === false
                            ? 'bg-rose-600'
                            : 'bg-neutral-400'
                    }`}
                  />
                  <span className="text-sm font-medium text-neutral-900">
                    {!healthChecked || isRefreshingStatus
                      ? 'Checking'
                      : healthInfo?.pymupdf_installed === true
                        ? 'PDF extraction ready'
                        : healthInfo?.pymupdf_installed === false
                          ? 'PDF extraction unavailable'
                          : 'Unknown'}
                  </span>
                </div>
                <p className="text-xs text-neutral-500">
                  OCR readiness is verified per uploaded document
                </p>
              </div>

              {/* Active AI Provider */}
              <div className="p-4 rounded-xl bg-neutral-50/80 border border-neutral-200/80 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs text-neutral-500">Active AI service</p>
                  <button
                    type="button"
                    onClick={() => setActiveTab('ai')}
                    className="text-xs font-medium text-blue-600 hover:text-blue-700 transition-colors duration-150 focus-ring rounded"
                  >
                    Change provider
                  </button>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      !aiStatusInfo || aiStatusInfo.message === 'Backend AI status endpoint unreachable.'
                        ? 'bg-neutral-400'
                        : aiStatusInfo.is_configured
                          ? 'bg-emerald-600'
                          : 'bg-amber-500'
                    }`}
                  />
                  <span className="text-sm font-medium text-neutral-900 truncate">
                    {!aiStatusInfo
                      ? 'Checking'
                      : aiStatusInfo.message === 'Backend AI status endpoint unreachable.'
                        ? 'Unavailable'
                        : `${aiStatusInfo.provider === 'openai' ? 'OpenAI' : 'Google Gemini'} · ${aiStatusInfo.model}`}
                  </span>
                </div>
                <p className="text-xs text-neutral-500">
                  {!aiStatusInfo
                    ? 'Fetching AI configuration'
                    : aiStatusInfo.message === 'Backend AI status endpoint unreachable.'
                      ? 'Unable to verify active provider'
                      : aiStatusInfo.is_configured
                        ? 'Configured and ready'
                        : 'Provider key not configured'}
                </p>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
