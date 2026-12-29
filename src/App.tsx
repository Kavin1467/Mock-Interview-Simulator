import React, { useEffect } from 'react';
import { Sidebar } from '@/components/layout/Sidebar';
import { TopBar } from '@/components/layout/TopBar';
import { Banner } from '@/components/common/ErrorBanner';
import { ConsentScreen } from '@/features/onboarding/ConsentScreen';
import { SetupView } from '@/features/setup/SetupView';
import { DocumentsView } from '@/features/documents/DocumentsView';
import { StudioPlaceholderView } from '@/features/interview/StudioPlaceholderView';
import { QuizView } from '@/features/quiz/QuizView';
import { CodingView } from '@/features/coding/CodingView';
import { AnalyticsView } from '@/features/analytics/AnalyticsView';
import { HistoryView } from '@/features/history/HistoryView';
import { SettingsView } from '@/features/settings/SettingsView';
import { useAppStore } from '@/stores/useAppStore';

export const App: React.FC = () => {
  const { activeTab, consentAcceptedAt, sidecar, initShell } = useAppStore();

  useEffect(() => {
    let cleanup: (() => void) | undefined;
    void initShell().then((fn) => {
      cleanup = fn;
    });
    return () => {
      cleanup?.();
    };
  }, [initShell]);

  if (!consentAcceptedAt) {
    return <ConsentScreen />;
  }

  return (
    <div className="flex h-full w-full bg-surface-950 text-slate-100">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar />
        <main className="flex-1 overflow-y-auto p-6">
          {sidecar.state === 'error' && sidecar.error && (
            <div className="mb-5">
              <Banner
                variant="error"
                message={`Local Python AI engine notice: ${sidecar.error}`}
              />
            </div>
          )}
          <div className="mx-auto max-w-6xl">
            {activeTab === 'setup' && <SetupView />}
            {activeTab === 'documents' && <DocumentsView />}
            {activeTab === 'studio' && <StudioPlaceholderView />}
            {activeTab === 'quiz' && <QuizView />}
            {activeTab === 'coding' && <CodingView />}
            {activeTab === 'analytics' && <AnalyticsView />}
            {activeTab === 'history' && <HistoryView />}
            {activeTab === 'settings' && <SettingsView />}
          </div>
        </main>
      </div>
    </div>
  );
};
