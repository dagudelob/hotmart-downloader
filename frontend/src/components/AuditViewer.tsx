import React from 'react';
import { FileSearch, RefreshCw } from 'lucide-react';

interface AuditViewerProps {
  auditOutput: string | null;
  syncChecking: boolean;
  onRunSyncCheck: () => void;
}

export const AuditViewer: React.FC<AuditViewerProps> = ({
  auditOutput,
  syncChecking,
  onRunSyncCheck
}) => {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-2xl space-y-4">
      <div className="flex items-center justify-between border-b border-slate-800 pb-3">
        <div className="flex items-center gap-2">
          <FileSearch className="w-5 h-5 text-brand-500" />
          <h2 className="font-semibold text-base text-white">Disk vs Web Discrepancies Audit</h2>
        </div>
        <button 
          onClick={onRunSyncCheck} 
          disabled={syncChecking}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white transition text-xs font-semibold shadow-lg shadow-indigo-600/10 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${syncChecking ? 'animate-spin' : ''}`} />
          {syncChecking ? 'Running Audit...' : 'Re-run Audit'}
        </button>
      </div>

      <div className="space-y-3">
        <p className="text-xs text-slate-400 leading-relaxed">
          This tab compares the modules and classes structure available on Hotmart Web against your local downloaded files on disk to highlight missing or misaligned files.
        </p>

        <pre className="bg-slate-950 border border-slate-800 rounded-lg p-4 font-mono text-xs text-slate-300 max-h-[60vh] overflow-y-auto whitespace-pre-wrap leading-relaxed">
          {auditOutput || 'No audit executed yet. Click "Re-run Audit" or "Audit Disk vs Web" from the sidebar to inspect discrepancies.'}
        </pre>
      </div>
    </div>
  );
};
