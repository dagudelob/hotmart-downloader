import React from 'react';
import { Terminal, RefreshCw } from 'lucide-react';

interface LogsViewerProps {
  logs: string;
  onRefreshLogs: () => void;
}

export const LogsViewer: React.FC<LogsViewerProps> = ({ logs, onRefreshLogs }) => {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-2xl space-y-4">
      <div className="flex items-center justify-between border-b border-slate-800 pb-2">
        <div className="flex items-center gap-2">
          <Terminal className="w-5 h-5 text-brand-500" />
          <h2 className="font-semibold text-base text-white">System Logs</h2>
        </div>
        <button 
          onClick={onRefreshLogs} 
          className="flex items-center gap-1.5 px-3 py-1 rounded-lg bg-slate-800 border border-slate-700 text-slate-300 hover:bg-slate-700 hover:text-white transition text-xs font-medium cursor-pointer"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>
      <pre className="bg-slate-950 border border-slate-800/80 rounded-lg p-4 font-mono text-xs text-slate-300 max-h-[60vh] overflow-y-auto whitespace-pre-wrap leading-relaxed">
        {logs}
      </pre>
    </div>
  );
};
