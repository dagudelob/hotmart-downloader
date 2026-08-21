import React, { useState, useEffect, useMemo } from 'react';
import { 
  FileSearch, RefreshCw, CheckCircle2, ArrowRight, AlertTriangle, 
  FolderSync, DownloadCloud, Sparkles, FolderOpen, Layers, HardDrive,
  Search, ArrowUpDown, Tag
} from 'lucide-react';
import type { SyncActionsReport, SyncOrphanItem } from '../types';

interface AuditViewerProps {
  auditOutput: string | null;
  actionsReport: SyncActionsReport | null;
  syncChecking: boolean;
  syncRenaming: boolean;
  onRunSyncCheck: () => void;
  onRunSyncRename: (customMoves?: any[]) => void;
}

export const AuditViewer: React.FC<AuditViewerProps> = ({
  auditOutput,
  actionsReport,
  syncChecking,
  syncRenaming,
  onRunSyncCheck,
  onRunSyncRename
}) => {
  // State for orphan assignments: map from orphan.file_path -> selected destination lesson_id
  const [orphanAssignments, setOrphanAssignments] = useState<Record<string, string>>({});
  
  // State for enabled automatic moves: set of move indexes
  const [enabledMoves, setEnabledMoves] = useState<Set<number>>(new Set());
  
  // UI controls for Orphans
  const [groupByFolder, setGroupByFolder] = useState<boolean>(true);
  const [orphanSearch, setOrphanSearch] = useState<string>('');
  const [sortBy, setSortBy] = useState<'confidence' | 'size_desc' | 'size_asc' | 'folder'>('confidence');
  const [showConsole, setShowConsole] = useState(false);

  // Initialize auto-suggestions and moves when actionsReport updates
  useEffect(() => {
    if (actionsReport) {
      // Auto-populate orphan assignments if confidence >= 70%
      const initialAssignments: Record<string, string> = {};
      actionsReport.orphans?.forEach(orphan => {
        if (orphan.suggested_lesson_id && orphan.confidence >= 70) {
          initialAssignments[orphan.file_path] = orphan.suggested_lesson_id;
        }
      });
      setOrphanAssignments(initialAssignments);

      // Default: enable all automatic moves
      const movesIndices = new Set<number>();
      actionsReport.moves?.forEach((_, idx) => movesIndices.add(idx));
      setEnabledMoves(movesIndices);
    }
  }, [actionsReport]);

  const handleToggleMove = (idx: number) => {
    setEnabledMoves(prev => {
      const next = new Set(prev);
      if (next.has(idx)) next.delete(idx);
      else next.add(idx);
      return next;
    });
  };

  const handleSelectOrphanDest = (filePath: string, lessonId: string) => {
    setOrphanAssignments(prev => {
      const next = { ...prev };
      if (!lessonId) {
        delete next[filePath];
      } else {
        next[filePath] = lessonId;
      }
      return next;
    });
  };

  // Quick batch-assign all orphan videos in a parent folder to their top suggestions
  const handleBatchAssignFolder = (orphansInGroup: SyncOrphanItem[]) => {
    setOrphanAssignments(prev => {
      const next = { ...prev };
      orphansInGroup.forEach(o => {
        if (o.suggested_lesson_id) {
          next[o.file_path] = o.suggested_lesson_id;
        }
      });
      return next;
    });
  };

  const handleApplyAll = () => {
    if (!actionsReport) return;

    const finalMoves: any[] = [];

    // 1. Add selected automatic moves
    actionsReport.moves?.forEach((move, idx) => {
      if (enabledMoves.has(idx)) {
        finalMoves.push(move);
      }
    });

    // 2. Add assigned orphan videos
    const destinationsMap = new Map(
      actionsReport.available_destinations?.map(d => [d.lesson_id, d])
    );

    actionsReport.orphans?.forEach(orphan => {
      const assignedLessonId = orphanAssignments[orphan.file_path];
      if (assignedLessonId && destinationsMap.has(assignedLessonId)) {
        const dest = destinationsMap.get(assignedLessonId)!;
        finalMoves.push({
          lesson_id: dest.lesson_id,
          name: dest.lesson_name,
          current_path: orphan.file_path,
          current_dir: orphan.current_dir,
          expected_path: dest.expected_path,
          expected_dir: dest.expected_dir,
          expected_filename: dest.expected_filename,
          file_size: orphan.file_size
        });
      }
    });

    if (finalMoves.length === 0) {
      alert("No hay cambios u opciones seleccionadas para reorganizar.");
      return;
    }

    onRunSyncRename(finalMoves);
  };

  // Filtered & Sorted Orphans
  const filteredOrphans = useMemo(() => {
    if (!actionsReport?.orphans) return [];
    let list = [...actionsReport.orphans];

    if (orphanSearch.trim()) {
      const q = orphanSearch.toLowerCase();
      list = list.filter(o => 
        o.filename.toLowerCase().includes(q) ||
        (o.parent_module_dir && o.parent_module_dir.toLowerCase().includes(q)) ||
        (o.suggested_lesson_name && o.suggested_lesson_name.toLowerCase().includes(q)) ||
        (o.size_matched_lesson_name && o.size_matched_lesson_name.toLowerCase().includes(q))
      );
    }

    list.sort((a, b) => {
      if (sortBy === 'confidence') return b.confidence - a.confidence;
      if (sortBy === 'size_desc') return b.file_size - a.file_size;
      if (sortBy === 'size_asc') return a.file_size - b.file_size;
      if (sortBy === 'folder') return (a.parent_module_dir || '').localeCompare(b.parent_module_dir || '');
      return 0;
    });

    return list;
  }, [actionsReport?.orphans, orphanSearch, sortBy]);

  // Grouped by parent folder
  const groupedOrphans = useMemo(() => {
    const groups: Record<string, SyncOrphanItem[]> = {};
    filteredOrphans.forEach(orphan => {
      const folder = orphan.parent_module_dir || orphan.current_dir || 'Raíz del Curso';
      if (!groups[folder]) groups[folder] = [];
      groups[folder].push(orphan);
    });
    return groups;
  }, [filteredOrphans]);

  const okCount = actionsReport?.ok?.length ?? 0;
  const autoMovesCount = actionsReport?.moves?.length ?? 0;
  const orphansCount = actionsReport?.orphans?.length ?? 0;
  const missingCount = actionsReport?.missing?.length ?? 0;

  const assignedOrphansCount = Object.keys(orphanAssignments).length;
  const selectedMovesCount = enabledMoves.size;
  const totalPlannedMoves = selectedMovesCount + assignedOrphansCount;

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-2xl space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-4 flex-wrap gap-3">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-brand-500/10 border border-brand-500/20 text-brand-400">
            <FileSearch className="w-5 h-5" />
          </div>
          <div>
            <h2 className="font-bold text-base text-white">Auditoría Disk vs Web (Ground Truth)</h2>
            <p className="text-xs text-slate-400">Compara por tamaño exacto de video, correlaciona carpetas padre y aplica reorganización física.</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button 
            onClick={onRunSyncCheck} 
            disabled={syncChecking || syncRenaming}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition text-xs font-semibold shadow-md disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncChecking ? 'animate-spin' : ''}`} />
            {syncChecking ? 'Analizando Disco...' : 'Re-ejecutar Auditoría'}
          </button>

          {totalPlannedMoves > 0 && (
            <button 
              onClick={handleApplyAll}
              disabled={syncChecking || syncRenaming}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 text-white transition text-xs font-bold shadow-lg shadow-purple-600/30 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed animate-pulse hover:animate-none"
            >
              {syncRenaming ? (
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <FolderSync className="w-3.5 h-3.5" />
              )}
              {syncRenaming ? 'Reorganizando...' : `Aplicar Reorganización (${totalPlannedMoves} archivos)`}
            </button>
          )}
        </div>
      </div>

      {/* Metric Cards Summary */}
      {actionsReport && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="bg-slate-950 p-3 rounded-lg border border-emerald-500/20 flex items-center gap-3">
            <div className="p-2 rounded-lg bg-emerald-500/10 text-emerald-400 shrink-0">
              <CheckCircle2 className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[11px] text-slate-400 font-medium leading-none mb-1">En Lugar Correcto</p>
              <p className="text-base font-bold text-emerald-400">{okCount}</p>
            </div>
          </div>

          <div className="bg-slate-950 p-3 rounded-lg border border-amber-500/20 flex items-center gap-3">
            <div className="p-2 rounded-lg bg-amber-500/10 text-amber-400 shrink-0">
              <FolderSync className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[11px] text-slate-400 font-medium leading-none mb-1">Movimientos Auto</p>
              <p className="text-base font-bold text-amber-400">{autoMovesCount}</p>
            </div>
          </div>

          <div className="bg-slate-950 p-3 rounded-lg border border-purple-500/30 flex items-center gap-3">
            <div className="p-2 rounded-lg bg-purple-500/10 text-purple-400 shrink-0">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[11px] text-slate-400 font-medium leading-none mb-1">Videos Acéfalos</p>
              <p className="text-base font-bold text-purple-400">{orphansCount}</p>
            </div>
          </div>

          <div className="bg-slate-950 p-3 rounded-lg border border-red-500/20 flex items-center gap-3">
            <div className="p-2 rounded-lg bg-red-500/10 text-red-400 shrink-0">
              <DownloadCloud className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[11px] text-slate-400 font-medium leading-none mb-1">Faltan por Descargar</p>
              <p className="text-base font-bold text-red-400">{missingCount}</p>
            </div>
          </div>
        </div>
      )}

      {/* 1. SECCIÓN: GESTOR DE VIDEOS ACÉFALOS (CON AGRUPACIÓN POR CARPETA PADRE Y TAMAÑO) */}
      {actionsReport && actionsReport.orphans && actionsReport.orphans.length > 0 && (
        <div className="space-y-4 bg-purple-950/10 border border-purple-900/40 rounded-xl p-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-purple-400" />
              <h3 className="text-sm font-bold text-purple-200">
                Videos Acéfalos en Disco ({orphansCount})
              </h3>
            </div>
            <span className="text-[11px] text-purple-300 bg-purple-900/30 px-2 py-0.5 rounded border border-purple-700/50">
              Asignados: {assignedOrphansCount}/{orphansCount}
            </span>
          </div>

          <p className="text-xs text-slate-400 leading-relaxed">
            Se encontraron videos descargados en tu disco que pertenecen a carpetas anteriores o con nombres modificados. El motor analiza <strong>tamaños de archivo (MB)</strong>, <strong>similitud Regex</strong> y <strong>carpetas padre</strong> para deducir su ubicación:
          </p>

          {/* Controls Bar: Search, View Mode & Sort */}
          <div className="flex items-center justify-between flex-wrap gap-2 pt-2 border-t border-purple-900/30 text-xs">
            <div className="flex items-center gap-2 flex-1 min-w-[200px]">
              <div className="relative w-full max-w-xs">
                <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
                <input
                  type="text"
                  placeholder="Buscar por nombre, carpeta o tamaño..."
                  value={orphanSearch}
                  onChange={(e) => setOrphanSearch(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 focus:border-purple-500 outline-none"
                />
              </div>
            </div>

            <div className="flex items-center gap-2">
              {/* Group By Folder Toggle */}
              <button
                type="button"
                onClick={() => setGroupByFolder(!groupByFolder)}
                className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-medium cursor-pointer transition ${
                  groupByFolder 
                    ? 'bg-purple-600/30 border-purple-500 text-purple-200' 
                    : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
                }`}
              >
                <Layers className="w-3.5 h-3.5" />
                {groupByFolder ? 'Agrupado por Carpeta Padre' : 'Vista Plana'}
              </button>

              {/* Sort Selector */}
              <div className="flex items-center gap-1 bg-slate-950 border border-slate-800 rounded-lg px-2 py-1">
                <ArrowUpDown className="w-3 h-3 text-slate-400" />
                <select
                  value={sortBy}
                  onChange={(e: any) => setSortBy(e.target.value)}
                  className="bg-transparent text-xs text-slate-300 outline-none cursor-pointer"
                >
                  <option value="confidence" className="bg-slate-900">Mayor Certeza</option>
                  <option value="size_desc" className="bg-slate-900">Tamaño: Mayor a Menor</option>
                  <option value="size_asc" className="bg-slate-900">Tamaño: Menor a Mayor</option>
                  <option value="folder" className="bg-slate-900">Por Carpeta</option>
                </select>
              </div>
            </div>
          </div>

          {/* Render Orphan Cards */}
          <div className="space-y-4 max-h-[50vh] overflow-y-auto pr-1">
            {groupByFolder ? (
              // Grouped View by Parent Folder
              Object.entries(groupedOrphans).map(([parentFolder, orphansInGroup], groupIdx) => {
                const totalGroupSizeMB = (orphansInGroup.reduce((acc, curr) => acc + curr.file_size, 0) / (1024 * 1024)).toFixed(1);
                const suggestedWebModule = orphansInGroup[0]?.parent_suggested_module;
                const parentScore = orphansInGroup[0]?.parent_suggested_score || 0;

                return (
                  <div key={groupIdx} className="border border-purple-900/50 rounded-lg bg-slate-950/70 p-3 space-y-3">
                    {/* Group Header */}
                    <div className="flex items-center justify-between flex-wrap gap-2 border-b border-purple-900/30 pb-2">
                      <div className="flex items-center gap-2">
                        <FolderOpen className="w-4 h-4 text-purple-400" />
                        <div>
                          <span className="text-xs font-bold text-purple-200">{parentFolder}</span>
                          <span className="ml-2 text-[10px] text-slate-400 bg-slate-900 px-1.5 py-0.5 rounded font-mono">
                            {orphansInGroup.length} videos • {totalGroupSizeMB} MB
                          </span>
                        </div>
                      </div>

                      {/* Parent Module Web Suggestion & Batch Button */}
                      <div className="flex items-center gap-2">
                        {suggestedWebModule && (
                          <span className="text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-2 py-0.5 rounded font-medium flex items-center gap-1">
                            <Sparkles className="w-2.5 h-2.5" />
                            Módulo Web: {suggestedWebModule} ({parentScore}%)
                          </span>
                        )}
                        <button
                          type="button"
                          onClick={() => handleBatchAssignFolder(orphansInGroup)}
                          className="text-[10px] bg-purple-600 hover:bg-purple-500 text-white px-2 py-1 rounded transition cursor-pointer font-semibold shadow"
                        >
                          Asignar Todos ({orphansInGroup.length})
                        </button>
                      </div>
                    </div>

                    {/* Videos inside this folder */}
                    <div className="space-y-2.5">
                      {orphansInGroup.map((orphan, idx) => renderOrphanCard(orphan, idx))}
                    </div>
                  </div>
                );
              })
            ) : (
              // Flat View
              filteredOrphans.map((orphan, idx) => renderOrphanCard(orphan, idx))
            )}
          </div>
        </div>
      )}

      {/* 2. SECCIÓN: REORGANIZACIONES AUTOMÁTICAS DETECTADAS */}
      {actionsReport && actionsReport.moves && actionsReport.moves.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
              <h3 className="text-xs font-bold text-amber-300 uppercase tracking-wider">
                Reorganizaciones Automáticas Detectadas ({autoMovesCount})
              </h3>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <button 
                type="button" 
                onClick={() => setEnabledMoves(new Set(actionsReport.moves.map((_, i) => i)))}
                className="text-brand-400 hover:underline cursor-pointer text-[11px]"
              >
                Seleccionar todos
              </button>
              <span className="text-slate-600">|</span>
              <button 
                type="button" 
                onClick={() => setEnabledMoves(new Set())}
                className="text-slate-400 hover:underline cursor-pointer text-[11px]"
              >
                Deseleccionar todos
              </button>
            </div>
          </div>

          <div className="max-h-[35vh] overflow-y-auto space-y-2 border border-slate-800 rounded-lg p-2 bg-slate-950/60">
            {actionsReport.moves.map((move, i) => {
              const isChecked = enabledMoves.has(i);
              const sizeMB = move.file_size ? `${(move.file_size / (1024 * 1024)).toFixed(1)} MB` : '';
              return (
                <div 
                  key={i} 
                  onClick={() => handleToggleMove(i)}
                  className={`p-2.5 rounded border text-xs space-y-1.5 cursor-pointer transition select-none ${
                    isChecked 
                      ? 'bg-slate-900/90 border-slate-700' 
                      : 'bg-slate-950/50 border-slate-900 opacity-60'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="font-semibold text-slate-200 truncate flex items-center gap-2">
                      <input 
                        type="checkbox" 
                        checked={isChecked} 
                        onChange={() => {}} 
                        className="rounded bg-slate-950 border-slate-700 text-brand-500 focus:ring-0 cursor-pointer"
                      />
                      <span className="text-brand-400 text-[10px] font-mono">#{i + 1}</span>
                      {move.name}
                      {sizeMB && (
                        <span className="text-[10px] text-slate-400 font-mono bg-slate-800 px-1 rounded">{sizeMB}</span>
                      )}
                    </div>
                    {move.confidence && (
                      <span className="text-[10px] text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/20 font-semibold shrink-0">
                        {move.confidence}% coincidencia
                      </span>
                    )}
                  </div>
                  
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px] pl-6">
                    <div className="p-1.5 rounded bg-red-950/20 border border-red-900/30 text-red-300 font-mono break-all">
                      <span className="block text-[9px] uppercase tracking-wider text-red-400/80 font-bold mb-0.5">Ubicación Actual:</span>
                      {move.current_dir || move.current_path}
                    </div>
                    <div className="p-1.5 rounded bg-emerald-950/20 border border-emerald-900/30 text-emerald-300 font-mono break-all flex items-start gap-1">
                      <ArrowRight className="w-3 h-3 text-emerald-400 shrink-0 mt-0.5" />
                      <div>
                        <span className="block text-[9px] uppercase tracking-wider text-emerald-400/80 font-bold mb-0.5">Destino Web (Ground Truth):</span>
                        {move.expected_dir || move.expected_path}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* 3. CONSOLA DE AUDITORÍA RAW */}
      <div className="space-y-2 pt-2 border-t border-slate-800">
        <button 
          onClick={() => setShowConsole(!showConsole)}
          className="text-xs text-slate-400 hover:text-slate-200 font-semibold uppercase tracking-wider flex items-center gap-1.5 cursor-pointer"
        >
          <span>{showConsole ? '▼' : '▶'}</span>
          Consola y Log Técnico de Auditoría
        </button>

        {showConsole && (
          <pre className="bg-slate-950 border border-slate-800 rounded-lg p-4 font-mono text-xs text-slate-300 max-h-[30vh] overflow-y-auto whitespace-pre-wrap leading-relaxed">
            {auditOutput || 'No audit executed yet. Click "Re-ejecutar Auditoría" above.'}
          </pre>
        )}
      </div>
    </div>
  );

  // Helper render function for orphan card
  function renderOrphanCard(orphan: SyncOrphanItem, idx: number) {
    const selectedDestId = orphanAssignments[orphan.file_path] || '';
    const sizeMB = (orphan.file_size / (1024 * 1024)).toFixed(1);

    return (
      <div 
        key={idx} 
        className={`p-3 rounded-lg border transition-colors space-y-2.5 ${
          selectedDestId 
            ? 'bg-slate-900/90 border-purple-500/50 ring-1 ring-purple-500/20' 
            : 'bg-slate-950 border-slate-800/90'
        }`}
      >
        {/* File Header */}
        <div className="flex items-start justify-between gap-3 flex-wrap">
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <HardDrive className="w-3.5 h-3.5 text-purple-400 shrink-0" />
              <span className="text-xs font-semibold text-slate-200 truncate">{orphan.filename}</span>
              <span className="text-[10px] text-purple-300 bg-purple-950 border border-purple-800/50 px-1.5 py-0.5 rounded font-mono font-bold">
                ⚖️ {sizeMB} MB
              </span>
            </div>
            <p className="text-[11px] font-mono text-slate-400 mt-0.5 truncate pl-5">
              Ubicación en disco: {orphan.current_dir}
            </p>
          </div>

          {/* Badges: Size match & Regex match */}
          <div className="flex items-center gap-1.5 flex-wrap">
            {orphan.size_matched_lesson_name && (
              <span className="text-[10px] font-bold px-2 py-0.5 rounded border bg-indigo-500/10 text-indigo-300 border-indigo-500/30 flex items-center gap-1">
                <Tag className="w-2.5 h-2.5" />
                Tamaño coincide: {orphan.size_matched_lesson_name}
              </span>
            )}

            {orphan.suggested_lesson_name && (
              <div className="flex items-center gap-1">
                <span className={`text-[10px] font-bold px-2 py-0.5 rounded border flex items-center gap-1 ${
                  orphan.confidence >= 80 
                    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30' 
                    : 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                }`}>
                  <Sparkles className="w-2.5 h-2.5" />
                  {orphan.confidence}% Coincidencia
                </span>
                {selectedDestId !== orphan.suggested_lesson_id && (
                  <button
                    type="button"
                    onClick={() => handleSelectOrphanDest(orphan.file_path, orphan.suggested_lesson_id!)}
                    className="text-[10px] bg-purple-600/20 hover:bg-purple-600 text-purple-300 hover:text-white px-2 py-0.5 rounded border border-purple-500/40 transition cursor-pointer font-medium"
                  >
                    Aceptar
                  </button>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Destination Dropdown Selector */}
        <div className="flex items-center gap-2 pt-1 border-t border-slate-800/80">
          <label className="text-[11px] font-semibold text-slate-400 whitespace-nowrap">Mover a lección:</label>
          <select
            value={selectedDestId}
            onChange={(e) => handleSelectOrphanDest(orphan.file_path, e.target.value)}
            className="flex-1 bg-slate-900 border border-slate-700 focus:border-purple-500 rounded-md px-2.5 py-1.5 text-xs text-slate-200 outline-none transition cursor-pointer"
          >
            <option value="">-- Dejar sin asignar / Ignorar archivo --</option>
            {actionsReport?.available_destinations?.map(dest => (
              <option key={dest.lesson_id} value={dest.lesson_id}>
                {dest.label}
              </option>
            ))}
          </select>
        </div>
      </div>
    );
  }
};
