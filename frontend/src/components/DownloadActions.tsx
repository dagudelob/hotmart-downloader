import React from 'react';
import { 
  Sliders, DownloadCloud, Download, FileSearch, RefreshCw, CheckCircle2 
} from 'lucide-react';

interface DownloadActionsProps {
  selectedCount: number;
  syncChecking: boolean;
  syncRenaming: boolean;
  onDownloadMissing: () => void;
  onDownloadSelected: () => void;
  onRunSyncCheck: () => void;
  onRunSyncRename: () => void;
}

export const DownloadActions: React.FC<DownloadActionsProps> = ({
  selectedCount,
  syncChecking,
  syncRenaming,
  onDownloadMissing,
  onDownloadSelected,
  onRunSyncCheck,
  onRunSyncRename
}) => {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-2xl space-y-4">
      <div className="flex items-center gap-2 border-b border-slate-800 pb-2">
        <Sliders className="w-5 h-5 text-brand-500" />
        <h2 className="font-semibold text-base text-white">Download Actions</h2>
      </div>
      <div className="flex flex-col gap-2">
        <button 
          onClick={onDownloadMissing}
          className="w-full py-3 bg-amber-600 hover:bg-amber-700 rounded-lg text-sm font-semibold text-white transition flex items-center justify-center gap-2 shadow-lg shadow-amber-600/10 cursor-pointer"
        >
          <DownloadCloud className="w-4 h-4" />
          Download Missing Classes
        </button>
        <button 
          onClick={onDownloadSelected}
          disabled={selectedCount === 0}
          className="w-full py-2.5 bg-emerald-600 hover:bg-emerald-700 disabled:bg-slate-800 disabled:text-slate-500 rounded-lg text-sm font-semibold text-white transition flex items-center justify-center gap-2 shadow-lg shadow-emerald-600/10 cursor-pointer disabled:cursor-not-allowed"
        >
          <Download className="w-4 h-4" />
          Download Selected ({selectedCount})
        </button>
        <div className="border-t border-slate-800 my-2 pt-2 text-xs text-slate-400 font-medium">
          Disk Structure Sync
        </div>
        <button 
          onClick={onRunSyncCheck}
          disabled={syncChecking || syncRenaming}
          className="w-full py-2 bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-800 disabled:text-slate-500 rounded-lg text-xs font-semibold text-white transition flex items-center justify-center gap-2 shadow-lg shadow-indigo-600/10 cursor-pointer disabled:cursor-not-allowed"
        >
          <FileSearch className={`w-3.5 h-3.5 ${syncChecking ? 'animate-spin' : ''}`} />
          {syncChecking ? 'Checking Structure...' : 'Audit Disk vs Web'}
        </button>
        <button 
          onClick={() => onRunSyncRename()}
          disabled={syncChecking || syncRenaming}
          className="w-full py-2 bg-purple-600 hover:bg-purple-700 disabled:bg-slate-800 disabled:text-slate-500 rounded-lg text-xs font-semibold text-white transition flex items-center justify-center gap-2 shadow-lg shadow-purple-600/10 cursor-pointer disabled:cursor-not-allowed"
        >
          {syncRenaming ? (
            <RefreshCw className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <CheckCircle2 className="w-3.5 h-3.5" />
          )}
          {syncRenaming ? 'Reorganizing Disk...' : 'Apply Reorganization'}
        </button>
      </div>
    </div>
  );
};
