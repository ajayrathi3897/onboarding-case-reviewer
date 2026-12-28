import { useCallback, useEffect, useState } from 'react';
import { errorMessage, listCases } from './api';
import { AddCaseDialog } from './components/AddCaseDialog';
import { CaseList } from './components/CaseList';
import { CaseView } from './components/CaseView';
import type { CaseSummary, RunMode } from './types';

export function App() {
  const [cases, setCases] = useState<CaseSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [mode, setMode] = useState<RunMode>('EXCEPTION_ONLY');
  const [adding, setAdding] = useState(false);

  const loadCases = useCallback(async () => {
    try {
      setCases(await listCases());
      setError(null);
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }, []);

  useEffect(() => {
    void loadCases();
  }, [loadCases]);

  function handleCreated(id: string) {
    setAdding(false);
    setSelectedId(id);
    void loadCases();
  }

  return (
    <div className="app">
      <header className="app-bar">
        <h1>Case reviewer</h1>
        <button type="button" onClick={() => setAdding(true)}>
          Add case
        </button>
      </header>
      <nav className="sidebar" aria-label="Cases">
        <CaseList
          cases={cases}
          error={error}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onRetry={() => void loadCases()}
        />
      </nav>
      <main className="content">
        {selectedId === null ? (
          <p className="empty">
            Select a case to see its details and run a review.
          </p>
        ) : (
          // The key gives every case its own state and stops the old polling.
          <CaseView
            key={selectedId}
            caseId={selectedId}
            mode={mode}
            onModeChange={setMode}
            onRunFinished={loadCases}
          />
        )}
      </main>
      {adding && (
        <AddCaseDialog
          onCreated={handleCreated}
          onClose={() => setAdding(false)}
        />
      )}
    </div>
  );
}
