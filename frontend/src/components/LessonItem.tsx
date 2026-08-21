import React from 'react';
import { CheckSquare, Square, CheckCircle2, FolderSync } from 'lucide-react';
import type { Lesson, DownloadProgress } from '../types';

interface LessonItemProps {
  moduleOrder: number;
  lesson: Lesson;
  isSelected: boolean;
  downloadProgress?: DownloadProgress;
  onToggleSelect: (id: string) => void;
}

export const LessonItem: React.FC<LessonItemProps> = ({
  moduleOrder,
  lesson,
  isSelected,
  downloadProgress,
  onToggleSelect
}) => {
  return (
    <div className="flex flex-col p-3 hover:bg-slate-900/50 border-b border-slate-900/30 transition last:border-b-0">
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-2.5 min-w-0">
          <button 
            type="button"
            onClick={() => onToggleSelect(lesson.id)}
            className="text-slate-400 hover:text-brand-500 transition-colors cursor-pointer"
          >
            {isSelected ? (
              <CheckSquare className="w-4 h-4 text-brand-500" />
            ) : (
              <Square className="w-4 h-4 text-slate-600" />
            )}
          </button>
          <span className="text-xs font-semibold text-slate-500">{moduleOrder}.{lesson.order}</span>
          <span className="text-xs font-medium text-slate-200 truncate">{lesson.name}</span>
        </div>
        
        <div className="flex items-center gap-2 shrink-0">
          {/* Attachment Indicators */}
          <div className="flex items-center gap-1 mr-2 text-[10px] text-slate-500">
            {lesson.has_video && <span className="bg-slate-800 px-1 rounded text-slate-400">Video</span>}
            {lesson.has_pdf && <span className="bg-slate-800 px-1 rounded text-slate-400">PDF</span>}
            {lesson.has_attached && <span className="bg-slate-800 px-1 rounded text-slate-400">Files</span>}
          </div>

          {/* Status badge */}
          {lesson.downloaded && (
            lesson.misplaced ? (
              <span 
                className="flex items-center gap-1 text-[10px] font-semibold bg-amber-500/10 text-amber-400 px-2 py-0.5 rounded border border-amber-500/30 cursor-help"
                title="This class is downloaded on disk but sits in an old/moved module folder. Run 'Disk vs Web Audit' to sync it."
              >
                <FolderSync className="w-3 h-3 text-amber-400 animate-pulse" />
                Downloaded (Misplaced)
              </span>
            ) : (
              <span className="flex items-center gap-1 text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 px-2 py-0.5 rounded border border-emerald-500/20">
                <CheckCircle2 className="w-2.5 h-2.5" />
                Downloaded
              </span>
            )
          )}
          
          {downloadProgress && downloadProgress.status !== 'Completed' && (
            <span className={`text-[10px] font-semibold px-2 py-0.5 rounded border ${
              downloadProgress.status.startsWith('Error')
                ? 'bg-red-500/10 text-red-400 border-red-500/20'
                : 'bg-amber-500/10 text-amber-400 border-amber-500/20'
            }`}>
              {downloadProgress.status}
            </span>
          )}
        </div>
      </div>

      {/* Progress row */}
      {downloadProgress && (
        <div className="mt-2.5 pl-6 flex items-center gap-3">
          <div className="flex-1 bg-slate-950 rounded-full h-1.5 overflow-hidden border border-slate-800">
            <div 
              className="bg-brand-500 h-full transition-all duration-300"
              style={{ width: `${downloadProgress.percentage}%` }}
            ></div>
          </div>
          <span className="text-[10px] font-mono text-slate-400 min-w-[32px] text-right">
            {downloadProgress.percentage}%
          </span>
        </div>
      )}
    </div>
  );
};
