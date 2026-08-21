import React from 'react';
import { 
  FileSearch, RefreshCw, CheckCircle2, ArrowRight, AlertTriangle, 
  FolderSync, DownloadCloud 
} from 'lucide-react';
import type { SyncActionsReport } from '../types';

interface AuditViewerProps {
  auditOutput: string | null;
  actionsReport: SyncActionsReport | null;
  syncChecking: boolean;
  syncRenaming: boolean;
  onRunSyncCheck: () => void;
  onRunSyncRename: () => void;
}

export const AuditViewer: React.FC<AuditViewerProps> = ({
  auditOutput,
  actionsReport,
  syncChecking,
  syncRenaming,
  onRunSyncCheck,
  onRunSyncRename
}) => {
  const hasMoves = actionsReport && actionsReport.moves && actionsReport.moves.length > 0;
  const okCount = actionsReport?.ok?.length ?? 0;
  const movesCount = actionsReport?.moves?.length ?? 0;
  const missingCount = actionsReport?.missing?.length ?? 0;

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-2xl space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-3 flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <FileSearch className="w-5 h-5 text-brand-500" />
          <div>
            <h2 className="font-semibold text-base text-white">Disk vs Web Discrepancies Audit</h2>
            <p className="text-xs text-slate-400">Ground truth is Hotmart Web. Detect and reorganize misplaced classes.</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button 
            onClick={onRunSyncCheck} 
            disabled={syncChecking || syncRenaming}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white transition text-xs font-semibold shadow-lg shadow-indigo-600/10 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncChecking ? 'animate-spin' : ''}`} />
            {syncChecking ? 'Running Audit...' : 'Re-run Audit'}
          </button>

          {hasMoves && (
            <button 
              onClick={onRunSyncRename}
              disabled={syncChecking || syncRenaming}
              className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 text-white transition text-xs font-semibold shadow-lg shadow-purple-600/20 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed animate-pulse hover:animate-none"
            >
              {syncRenaming ? (
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <FolderSync className="w-3.5 h-3.5" />
              )}
              {syncRenaming ? 'Reorganizing Disk...' : `Apply Reorganization (${movesCount} items)`}
            </button>
          )}
        </div>
      </div>

      {/* Metric Cards Summary */}
      {actionsReport && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="bg-slate-950 p-3.5 rounded-lg border border-emerald-500/20 flex items-center gap-3">
            <div className="p-2 rounded-lg bg-emerald-500/10 text-emerald-400">
              <CheckCircle2 className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs text-slate-400 font-medium">In Correct Place</p>
              <p className="text-lg font-bold text-emerald-400">{okCount} classes</p>
            </div>
          </div>

          <div className="bg-slate-950 p-3.5 rounded-lg border border-amber-500/20 flex items-center gap-3">
            <div className="p-2 rounded-lg bg-amber-500/10 text-amber-400">
              <FolderSync className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs text-slate-400 font-medium">Misplaced / Need Move</p>
              <p className="text-lg font-bold text-amber-400">{movesCount} classes</p>
            </div>
          </div>

          <div className="bg-slate-950 p-3.5 rounded-lg border border-red-500/20 flex items-center gap-3">
            <div className="p-2 rounded-lg bg-red-500/10 text-red-400">
              <DownloadCloud className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs text-slate-400 font-medium">Missing (Not on Disk)</p>
              <p className="text-lg font-bold text-red-400">{missingCount} classes</p>
            </div>
          </div>
        </div>
      )}

      {/* Proposed Moves Table */}
      {hasMoves && (
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400" />
            <h3 className="text-xs font-bold text-amber-300 uppercase tracking-wider">
              Classes Found in Outdated Folders ({movesCount})
            </h3>
          </div>
          <div className="max-h-[35vh] overflow-y-auto space-y-2 border border-slate-800 rounded-lg p-2 bg-slate-950/60">
            {actionsReport.moves.map((move, i) => (
              <div key={i} className="p-2.5 rounded bg-slate-900/80 border border-slate-800 text-xs space-y-1.5">
                <div className="font-semibold text-slate-200 truncate flex items-center gap-1.5">
                  <span className="text-brand-400 text-[10px] font-mono">#{i + 1}</span>
                  {move.name}
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px]">
                  <div className="p-1.5 rounded bg-red-950/20 border border-red-900/30 text-red-300 font-mono break-all">
                    <span className="block text-[9px] uppercase tracking-wider text-red-400/80 font-bold mb-0.5">Current Disk Location:</span>
                    {move.current_dir || move.current_path}
                  </div>
                  <div className="p-1.5 rounded bg-emerald-950/20 border border-emerald-900/30 text-emerald-300 font-mono break-all flex items-start gap-1">
                    <ArrowRight className="w-3 h-3 text-emerald-400 shrink-0 mt-0.5" />
                    <div>
                      <span className="block text-[9px] uppercase tracking-wider text-emerald-400/80 font-bold mb-0.5">Target Web Location:</span>
                      {move.expected_dir || move.expected_path}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Raw Output Log */}
      <div className="space-y-2">
        <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider">Audit Console Output</label>
        <pre className="bg-slate-950 border border-slate-800 rounded-lg p-4 font-mono text-xs text-slate-300 max-h-[35vh] overflow-y-auto whitespace-pre-wrap leading-relaxed">
          {auditOutput || 'No audit executed yet. Click "Re-run Audit" above to check discrepancies.'}
        </pre>
      </div>
    </div>
  );
};
