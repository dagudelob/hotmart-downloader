import React from 'react';
import { 
  ListVideo, CheckSquare, DownloadCloud, Square, ArrowUpDown, 
  ChevronDown 
} from 'lucide-react';
import type { Module, DownloadProgress } from '../types';
import { LessonItem } from './LessonItem';

interface ModuleListProps {
  modules: Module[];
  selectedLessonIds: Set<string>;
  activeDownloads: Record<string, DownloadProgress>;
  expandedModules: Record<number, boolean>;
  sortOrder: 'asc' | 'desc';
  onToggleModule: (order: number) => void;
  onSelectLesson: (id: string) => void;
  onSelectAll: () => void;
  onSelectMissing: () => void;
  onDeselectAll: () => void;
  onToggleSort: () => void;
  onSelectAllInModule: (module: Module, e: React.MouseEvent) => void;
  onDeselectAllInModule: (module: Module, e: React.MouseEvent) => void;
}

export const ModuleList: React.FC<ModuleListProps> = ({
  modules,
  selectedLessonIds,
  activeDownloads,
  expandedModules,
  sortOrder,
  onToggleModule,
  onSelectLesson,
  onSelectAll,
  onSelectMissing,
  onDeselectAll,
  onToggleSort,
  onSelectAllInModule,
  onDeselectAllInModule
}) => {
  const sortedModules = [...modules].sort((a, b) => {
    return sortOrder === 'asc' ? a.order - b.order : b.order - a.order;
  });

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-2xl space-y-4">
      {/* Controls Header */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-3 flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <ListVideo className="w-5 h-5 text-brand-500" />
          <h2 className="font-semibold text-base text-white">Course Structure</h2>
        </div>

        <div className="flex items-center gap-2 flex-wrap text-xs">
          <button 
            onClick={onSelectAll}
            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 transition flex items-center gap-1 font-medium cursor-pointer"
          >
            <CheckSquare className="w-3.5 h-3.5 text-brand-400" /> Select All
          </button>
          <button 
            onClick={onSelectMissing}
            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 transition flex items-center gap-1 font-medium cursor-pointer"
          >
            <DownloadCloud className="w-3.5 h-3.5 text-amber-400" /> Select Missing
          </button>
          <button 
            onClick={onDeselectAll}
            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 transition flex items-center gap-1 font-medium cursor-pointer"
          >
            <Square className="w-3.5 h-3.5 text-slate-400" /> Deselect All
          </button>
          <button 
            onClick={onToggleSort}
            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 transition flex items-center gap-1 font-medium ml-2 border border-slate-700 cursor-pointer"
            title="Sort Order"
          >
            <ArrowUpDown className="w-3.5 h-3.5 text-brand-400" /> {sortOrder.toUpperCase()}
          </button>
        </div>
      </div>

      {/* Modules Accordion */}
      <div className="space-y-3 max-h-[65vh] overflow-y-auto pr-1">
        {sortedModules.map(mod => {
          const isExpanded = !!expandedModules[mod.order];
          const totalLessons = mod.lessons.length;
          const downloadedCount = mod.lessons.filter(l => l.downloaded).length;

          const isAllDownloaded = totalLessons > 0 && downloadedCount === totalLessons;
          const isPartiallyDownloaded = downloadedCount > 0 && downloadedCount < totalLessons;

          // Color theme based on download status
          const containerStyle = isAllDownloaded
            ? "border-emerald-500/40 bg-emerald-950/10 border-l-4 border-l-emerald-500"
            : isPartiallyDownloaded
            ? "border-amber-500/40 bg-amber-950/10 border-l-4 border-l-amber-500"
            : "border-red-500/30 bg-slate-950/45 border-l-4 border-l-red-500";

          const badgeStyle = isAllDownloaded
            ? "text-emerald-400 bg-emerald-500/10 border-emerald-500/30"
            : isPartiallyDownloaded
            ? "text-amber-400 bg-amber-500/10 border-amber-500/30"
            : "text-red-400 bg-red-500/10 border-red-500/30";

          const countTextStyle = isAllDownloaded
            ? "text-emerald-400 font-semibold"
            : isPartiallyDownloaded
            ? "text-amber-400 font-semibold"
            : "text-red-400/80 font-medium";

          return (
            <div key={mod.order} className={`border rounded-lg overflow-hidden transition-colors ${containerStyle}`}>
              {/* Header */}
              <div 
                onClick={() => onToggleModule(mod.order)}
                className="flex items-center justify-between p-3.5 bg-slate-900/60 cursor-pointer hover:bg-slate-900 transition select-none"
              >
                <div className="flex items-center gap-2 min-w-0 mr-4">
                  <span className={`text-[10px] px-2 py-0.5 rounded border font-bold whitespace-nowrap ${badgeStyle}`}>
                    Module {mod.order}
                  </span>
                  <span className="text-sm font-semibold text-slate-200 truncate">{mod.name}</span>
                </div>
                <div className="flex items-center gap-3">
                  <div className="flex items-center gap-1" onClick={e => e.stopPropagation()}>
                    <button 
                      onClick={(e) => onSelectAllInModule(mod, e)}
                      className="px-2 py-0.5 bg-slate-800 hover:bg-brand-500 hover:text-white text-[9px] rounded border border-slate-700 hover:border-brand-500 transition text-slate-300 font-medium cursor-pointer"
                    >
                      Select All
                    </button>
                    <button 
                      onClick={(e) => onDeselectAllInModule(mod, e)}
                      className="px-2 py-0.5 bg-slate-800 hover:bg-brand-500 hover:text-white text-[9px] rounded border border-slate-700 hover:border-brand-500 transition text-slate-300 font-medium cursor-pointer"
                    >
                      Deselect All
                    </button>
                  </div>
                  <span className={`text-xs whitespace-nowrap ${countTextStyle}`}>
                    {mod.lessons.length} classes ({downloadedCount}/{totalLessons} downloaded)
                  </span>
                  <ChevronDown className={`w-4 h-4 text-slate-400 transition-transform duration-300 ${isExpanded ? 'rotate-180' : ''}`} />
                </div>
              </div>

              {/* Lessons List */}
              {isExpanded && (
                <div className="border-t border-slate-800 bg-slate-900/10">
                  {mod.lessons.map(les => (
                    <LessonItem
                      key={les.id}
                      moduleOrder={mod.order}
                      lesson={les}
                      isSelected={selectedLessonIds.has(les.id)}
                      downloadProgress={activeDownloads[les.id]}
                      onToggleSelect={onSelectLesson}
                    />
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
