import { useEffect, useRef, useState } from 'react';
import { createCase, errorMessage } from '../api';
import { ErrorMessage } from './common';

interface Props {
  onCreated: (id: string) => void;
  onClose: () => void;
}

export function AddCaseDialog({ onCreated, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [text, setText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      onCreated((await createCase(text)).id);
    } catch (failure) {
      setError(errorMessage(failure));
      setSaving(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      aria-labelledby="add-case-title"
      // Escape closes the dialog through React, so the state stays correct.
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <h2 id="add-case-title">Add case</h2>
      <p>
        Paste a case as JSON, using the format of the files in the samples
        folder. Use synthetic data only.
      </p>
      <label htmlFor="case-json">Case JSON</label>
      <textarea
        id="case-json"
        className="code"
        rows={14}
        spellCheck={false}
        value={text}
        disabled={saving}
        onChange={(event) => setText(event.target.value)}
      />
      {error && <ErrorMessage text={error} />}
      <div className="buttons end">
        <button type="button" onClick={onClose} disabled={saving}>
          Cancel
        </button>
        <button
          type="button"
          className="primary"
          onClick={() => void save()}
          disabled={saving}
        >
          Save case
        </button>
      </div>
    </dialog>
  );
}
