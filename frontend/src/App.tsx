import React, { useState, useEffect, useRef } from 'react';
import { Lock, ListVideo, FileSearch, Terminal, AlertTriangle, X } from 'lucide-react';
import type { Module, SubdomainItem, DownloadProgress, SyncActionsReport } from './types';
import { Navbar } from './components/Navbar';
import { TokenScriptModal } from './components/TokenScriptModal';
import { AuthCard } from './components/AuthCard';
import { DownloadActions } from './components/DownloadActions';
import { ModuleList } from './components/ModuleList';
import { AuditViewer } from './components/AuditViewer';
import { LogsViewer } from './components/LogsViewer';

export default function App() {
  // State variables
  const [token, setToken] = useState('');
  const [subdomain, setSubdomain] = useState('');
  const [manualSubdomain, setManualSubdomain] = useState('');
  const [productId, setProductId] = useState('');
  const [downloadDir, setDownloadDir] = useState('');
  const [subdomains, setSubdomains] = useState<SubdomainItem[]>([]);
  const [tokenPresent, setTokenPresent] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loginError, setLoginError] = useState('');
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [syncChecking, setSyncChecking] = useState(false);
  const [syncRenaming, setSyncRenaming] = useState(false);
  const [auditOutput, setAuditOutput] = useState<string | null>(null);
  const [actionsReport, setActionsReport] = useState<SyncActionsReport | null>(null);
  
  const [modules, setModules] = useState<Module[]>([]);
  const [selectedLessonIds, setSelectedLessonIds] = useState<Set<string>>(new Set());
  const [activeDownloads, setActiveDownloads] = useState<Record<string, DownloadProgress>>({});
  const [logs, setLogs] = useState('Loading logs...');
  
  const [activeTab, setActiveTab] = useState<'modules' | 'logs' | 'audit'>('modules');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('asc');
  
  // Script modal states
  const [showScriptModal, setShowScriptModal] = useState(false);
  const [copiedScript, setCopiedScript] = useState(false);
  
  // UI States
  const [isCredsCollapsed, setIsCredsCollapsed] = useState(false);
  const [isCredsFloating, setIsCredsFloating] = useState(false);
  const [expandedModules, setExpandedModules] = useState<Record<number, boolean>>({});

  const wsRef = useRef<WebSocket | null>(null);

  const getScriptText = () => {
    return `(function () {
    let tokenFound = null;
    for (let i = 0; i < localStorage.length; i++) {
        const value = localStorage.getItem(localStorage.key(i));
        if (value && value.includes("eyJ")) {
            const match = value.match(/eyJ[A-Za-z0-9-_=]+\\.[A-Za-z0-9-_=]+\\.?[A-Za-z0-9-_.+/=]*/);
            if (match) { tokenFound = match[0]; break; }
        }
    }
    if (!tokenFound) {
        for (let i = 0; i < sessionStorage.length; i++) {
            const value = sessionStorage.getItem(sessionStorage.key(i));
            if (value && value.includes("eyJ")) {
                const match = value.match(/eyJ[A-Za-z0-9-_=]+\\.[A-Za-z0-9-_=]+\\.?[A-Za-z0-9-_.+/=]*/);
                if (match) { tokenFound = match[0]; break; }
            }
        }
    }

    if (!tokenFound) {
        alert("Token not found. Make sure you are logged into your Hotmart course player page.");
        return;
    }

    let subdomains = [];
    const hostname = window.location.hostname;
    const pathname = window.location.pathname;

    if (hostname.includes(".club.hotmart.com")) {
        subdomains.push(hostname.split(".")[0]);
    } else {
        const clubMatch = pathname.match(/\\/club\\/([^/]+)/);
        if (clubMatch) subdomains.push(clubMatch[1]);
    }

    for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        const val = localStorage.getItem(key);
        if (key && key.includes("club") && val && typeof val === "string" && val.length < 50) {
            if (!subdomains.includes(val) && !val.includes("{")) subdomains.push(val);
        }
    }

    let productIds = [];
    const prodMatch = pathname.match(/\\/(?:products|player)\\/([0-9]+)/);
    if (prodMatch) productIds.push(prodMatch[1]);

    for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        if (key && (key.includes("productId") || key.includes("product-id"))) {
            const val = localStorage.getItem(key);
            if (val && !productIds.includes(val)) productIds.push(val);
        }
    }

    const payload = {
        token: tokenFound,
        subdomain: subdomains.length === 1 ? subdomains[0] : (subdomains.length > 0 ? subdomains : ""),
        product_id: productIds.length === 1 ? productIds[0] : (productIds.length > 0 ? productIds : "")
    };

    copy(JSON.stringify(payload, null, 2));
    alert("Token & Course Info JSON copied to clipboard!\\n\\nYou can paste this JSON (or just the raw token) into the 'Bearer / SSO Token' box in the Web app.");
})();`;
  };

  const performLogin = async (
    tokenVal: string, 
    subdomainVal: string, 
    productIdVal: string, 
    downloadDirVal: string
  ) => {
    setLoading(true);
    setLoginError('');

    if (!tokenVal) {
      setLoginError('Please enter the Bearer token.');
      setLoading(false);
      return;
    }

    try {
      const res = await fetch(`${apiHost}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          token: tokenVal,
          subdomain: subdomainVal,
          product_id: productIdVal,
          download_dir: downloadDirVal
        })
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Unknown auth error.');

      setModules(data.modules || []);
      setIsAuthenticated(true);
      
      // Auto expand first module
      if (data.modules && data.modules.length > 0) {
        setExpandedModules({ [data.modules[0].order]: true });
      }
    } catch (err: any) {
      setLoginError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleTokenChange = async (value: string) => {
    const trimmed = value.trim();
    let newToken = value;
    let newSubdomain = '';
    let newProductId = '';

    // Option 1: Parse full JSON object if user pastes JSON
    if (trimmed.startsWith("{") && trimmed.endsWith("}")) {
      try {
        const parsed = JSON.parse(trimmed);
        
        // Extract token
        if (parsed.token) {
          newToken = String(parsed.token).trim();
          setToken(newToken);
        }

        // Extract subdomain (can be string or array)
        if (parsed.subdomain) {
          if (Array.isArray(parsed.subdomain)) {
            newSubdomain = parsed.subdomain[0] || '';
            setManualSubdomain(newSubdomain);
            setSubdomain('');
            // Add all extracted subdomains to subdomains list
            const formatted = parsed.subdomain.map((s: string) => ({
              subdomain: s,
              source: 'script',
              name: s
            }));
            setSubdomains(prev => {
              const existing = new Set(prev.map(p => p.subdomain));
              const newItems = formatted.filter((f: SubdomainItem) => !existing.has(f.subdomain));
              return [...prev, ...newItems];
            });
          } else {
            newSubdomain = String(parsed.subdomain).trim();
            setManualSubdomain(newSubdomain);
            setSubdomain('');
          }
        }

        // Extract product_id (can be string, number or array)
        if (parsed.product_id || parsed.productId) {
          const pid = parsed.product_id || parsed.productId;
          newProductId = Array.isArray(pid) ? String(pid[0]).trim() : String(pid).trim();
          setProductId(newProductId);
        }

        // If a valid JSON payload with token is pasted, automatically connect/refresh!
        if (newToken) {
          const targetSub = newSubdomain || subdomain || manualSubdomain;
          if (targetSub) {
            await performLogin(newToken, targetSub, newProductId || productId, downloadDir);
          }
        }
        return;
      } catch (e) {
        // Fallback to plain text if JSON parse fails
      }
    }

    // Option 2: Check for TOKEN= / SUBDOMAIN= / PRODUCT_ID= KEY-VALUE block
    if (value.includes("TOKEN=") || value.includes("SUBDOMAIN=")) {
      const tokenMatch = value.match(/TOKEN=["']?([^"'\n]+)["']?/);
      const subMatch = value.match(/SUBDOMAIN=["']?([^"'\n]+)["']?/);
      const prodMatch = value.match(/PRODUCT_ID=["']?([^"'\n]+)["']?/);

      if (tokenMatch && tokenMatch[1]) {
        newToken = tokenMatch[1].trim();
        setToken(newToken);
      } else {
        newToken = value.trim();
        setToken(newToken);
      }

      if (subMatch && subMatch[1]) {
        newSubdomain = subMatch[1].trim();
        setManualSubdomain(newSubdomain);
        setSubdomain('');
      }
      if (prodMatch && prodMatch[1]) {
        newProductId = prodMatch[1].trim();
        setProductId(newProductId);
      }

      if (newToken) {
        const targetSub = newSubdomain || subdomain || manualSubdomain;
        if (targetSub) {
          await performLogin(newToken, targetSub, newProductId || productId, downloadDir);
        }
      }
      return;
    }

    // Option 3: Plain raw Token string
    setToken(value);
  };

  const copyTokenScript = () => {
    navigator.clipboard.writeText(getScriptText());
    setCopiedScript(true);
    setShowScriptModal(true);
    setTimeout(() => setCopiedScript(false), 3000);
  };

  const hasRequiredCredentials = Boolean(token.trim() && (subdomain || manualSubdomain.trim()));
  const isLocalHost = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
  const apiHost = isLocalHost ? `http://${window.location.hostname}:8000` : '';
  const wsHost = isLocalHost ? `ws://${window.location.hostname}:8000` : '';

  // Get initial status
  useEffect(() => {
    fetch(`${apiHost}/`)
      .then(res => res.json())
      .then(data => {
        if (data.env_download_dir) setDownloadDir(data.env_download_dir);
        if (data.env_token_present) setTokenPresent(true);
      })
      .catch(err => console.error("Error checking root status:", err));

    loadSubdomains();
  }, []);

  // Set up WebSocket connection for progress updates
  useEffect(() => {
    function connectWS() {
      const socket = new WebSocket(`${wsHost || (window.location.protocol === 'https:' ? 'wss:' : 'ws:') + '//' + window.location.host}/ws/progress`);
      wsRef.current = socket;

      socket.onmessage = (event) => {
        const data = JSON.parse(event.data);

        if (data.type === 'disk_full_error') {
          setDownloadError(data.message || 'Sin espacio en disco. No se pudieron descargar los videos.');
          return;
        }

        if (!data.lesson_id) return;

        setActiveDownloads(prev => ({
          ...prev,
          [data.lesson_id]: {
            percentage: data.percentage,
            status: data.status
          }
        }));

        if (typeof data.status === 'string' && (data.status.toLowerCase().includes('sin espacio') || data.status.toLowerCase().includes('no space'))) {
          setDownloadError(data.status);
        }
        
        // If completed, update modules downloaded state
        if (data.status === 'Completed') {
          setModules(prevMods => 
            prevMods.map(mod => ({
              ...mod,
              lessons: mod.lessons.map(les => 
                les.id === data.lesson_id ? { ...les, downloaded: true } : les
              )
            }))
          );
        }
      };

      socket.onclose = () => {
        setTimeout(connectWS, 3000);
      };
    }

    connectWS();
    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  // Polling active download status when authenticated
  useEffect(() => {
    if (isAuthenticated) {
      fetch(`${apiHost}/api/downloads/status`)
        .then(res => res.json())
        .then(data => {
          setActiveDownloads(data);
        })
        .catch(err => console.error("Error fetching downloads status:", err));
    }
  }, [isAuthenticated]);

  const loadSubdomains = async () => {
    try {
      const res = await fetch(`${apiHost}/api/subdomains`);
      if (!res.ok) throw new Error(`HTTP error ${res.status}`);
      const data = await res.json();
      setSubdomains(data.subdomains || []);
      setTokenPresent(data.token_present || false);
    } catch (err: any) {
      console.error("Error loading subdomains:", err);
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    const targetSubdomain = subdomain || manualSubdomain;
    await performLogin(token, targetSubdomain, productId, downloadDir);
  };

  const handleLogout = () => {
    setIsAuthenticated(false);
    setModules([]);
    setSelectedLessonIds(new Set());
  };

  const fetchLogs = async () => {
    try {
      const res = await fetch(`${apiHost}/api/logs`);
      const data = await res.json();
      setLogs(data.logs || 'No logs.');
    } catch (err: any) {
      setLogs(`Error: ${err.message}`);
    }
  };

  useEffect(() => {
    if (activeTab === 'logs') {
      fetchLogs();
      const interval = setInterval(fetchLogs, 4000);
      return () => clearInterval(interval);
    }
  }, [activeTab]);

  const toggleModule = (modOrder: number) => {
    setExpandedModules(prev => ({
      ...prev,
      [modOrder]: !prev[modOrder]
    }));
  };

  // Selection handlers
  const handleSelectLesson = (lessonId: string) => {
    const next = new Set(selectedLessonIds);
    if (next.has(lessonId)) {
      next.delete(lessonId);
    } else {
      next.add(lessonId);
    }
    setSelectedLessonIds(next);
  };

  const selectAll = () => {
    const allIds = new Set<string>();
    modules.forEach(mod => {
      mod.lessons.forEach(l => allIds.add(l.id));
    });
    setSelectedLessonIds(allIds);
  };

  const deselectAll = () => {
    setSelectedLessonIds(new Set());
  };

  const selectMissing = () => {
    const missingIds = new Set<string>();
    modules.forEach(mod => {
      mod.lessons.forEach(l => {
        if (!l.downloaded) missingIds.add(l.id);
      });
    });
    setSelectedLessonIds(missingIds);
  };

  const selectAllInModule = (mod: Module, e: React.MouseEvent) => {
    e.stopPropagation();
    const next = new Set(selectedLessonIds);
    mod.lessons.forEach(l => next.add(l.id));
    setSelectedLessonIds(next);
  };

  const deselectAllInModule = (mod: Module, e: React.MouseEvent) => {
    e.stopPropagation();
    const next = new Set(selectedLessonIds);
    mod.lessons.forEach(l => next.delete(l.id));
    setSelectedLessonIds(next);
  };

  const triggerDownload = async (lessonIds: string[]) => {
    if (lessonIds.length === 0) return;
    setDownloadError(null);
    
    // Add temporary status to local UI state
    setActiveDownloads(prev => {
      const next = { ...prev };
      lessonIds.forEach(id => {
        next[id] = { percentage: 0, status: 'Queued' };
      });
      return next;
    });

    try {
      const res = await fetch(`${apiHost}/api/download`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lesson_ids: lessonIds })
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        const msg = errData.error || 'Failed to start download';
        setActiveDownloads(prev => {
          const next = { ...prev };
          lessonIds.forEach(id => {
            next[id] = { percentage: 0, status: `Error: ${msg}` };
          });
          return next;
        });
        setDownloadError(msg);
        throw new Error(msg);
      }
    } catch (err: any) {
      alert(err.message);
    }
  };

  const downloadSelected = () => {
    triggerDownload(Array.from(selectedLessonIds));
  };

  const downloadMissing = () => {
    const missingIds: string[] = [];
    modules.forEach(mod => {
      mod.lessons.forEach(l => {
        if (!l.downloaded) missingIds.push(l.id);
      });
    });
    triggerDownload(missingIds);
  };

  const refreshCourseData = async () => {
    const targetSubdomain = subdomain || manualSubdomain;
    if (!token) return;
    try {
      const res = await fetch(`${apiHost}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          token,
          subdomain: targetSubdomain,
          product_id: productId,
          download_dir: downloadDir
        })
      });
      const data = await res.json();
      if (res.ok) {
        setModules(data.modules || []);
      }
    } catch (err) {
      console.error("Failed to refresh course data:", err);
    }
  };

  const runSyncCheck = async () => {
    setSyncChecking(true);
    setActiveTab('audit');
    try {
      const res = await fetch(`${apiHost}/api/sync/check`, { method: 'POST' });
      const data = await res.json();
      if (res.ok) {
        const out = `=== AUDIT DISK VS WEB RESULT ===\n\nSTDOUT:\n${data.stdout || '(Empty)'}\n\nSTDERR:\n${data.stderr || '(Empty)'}`;
        setAuditOutput(out);
        if (data.actions) {
          setActionsReport(data.actions);
        }
        setLogs(prev => `${out}\n\n${prev}`);
      } else {
        const errOut = `Audit error: ${data.error || 'Failed to check sync'}`;
        setAuditOutput(errOut);
      }
    } catch (err: any) {
      setAuditOutput(`Error executing audit: ${err.message}`);
    } finally {
      setSyncChecking(false);
    }
  };

  const runSyncRename = async (customMoves?: any) => {
    const validCustomMoves = Array.isArray(customMoves) ? customMoves : null;
    const confirmMsg = validCustomMoves && validCustomMoves.length > 0
      ? `¿Estás seguro de que deseas reorganizar ${validCustomMoves.length} archivos en el disco hacia las carpetas de la web?`
      : '¿Estás seguro de que deseas reorganizar los archivos físicamente en el disco hacia las carpetas correctas de la web?';
    
    if (!confirm(confirmMsg)) return;
    setSyncRenaming(true);
    try {
      const res = await fetch(`${apiHost}/api/sync/rename`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ custom_moves: validCustomMoves })
      });
      const data = await res.json();
      if (res.ok) {
        const out = `=== REORGANIZATION OUTPUT ===\n\nSTDOUT:\n${data.stdout || '(Empty)'}\n\nSTDERR:\n${data.stderr || '(Empty)'}`;
        setLogs(prev => `${out}\n\n${prev}`);
        setActionsReport(null);
        setActiveTab('logs');
        await refreshCourseData();
      } else {
        alert(data.error || 'Failed to rename sync');
      }
    } catch (err: any) {
      alert(err.message);
    } finally {
      setSyncRenaming(false);
    }
  };




  return (
    <div className="bg-slate-950 text-slate-100 min-h-screen flex flex-col font-sans selection:bg-brand-500/30 selection:text-white">
      {/* Script Copy & Tutorial Modal */}
      <TokenScriptModal
        isOpen={showScriptModal}
        onClose={() => setShowScriptModal(false)}
        onCopyScript={copyTokenScript}
      />

      {/* Header */}
      <Navbar
        isAuthenticated={isAuthenticated}
        activeSubdomain={subdomain || manualSubdomain}
        onLogout={handleLogout}
      />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-8 flex flex-col lg:flex-row gap-8 relative">
        
        {/* Left Column: Settings / Credentials */}
        <div 
          className={`w-full lg:w-1/3 space-y-6 ${
            isCredsFloating 
              ? 'lg:fixed lg:bottom-6 lg:left-6 lg:z-40 lg:max-w-xs' 
              : ''
          }`}
        >
          <AuthCard
            isAuthenticated={isAuthenticated}
            isCredsCollapsed={isCredsCollapsed}
            isCredsFloating={isCredsFloating}
            loading={loading}
            copiedScript={copiedScript}
            tokenPresent={tokenPresent}
            hasRequiredCredentials={hasRequiredCredentials}
            token={token}
            subdomain={subdomain}
            manualSubdomain={manualSubdomain}
            productId={productId}
            downloadDir={downloadDir}
            subdomains={subdomains}
            loginError={loginError}
            onToggleFloating={() => setIsCredsFloating(!isCredsFloating)}
            onToggleCollapsed={() => setIsCredsCollapsed(!isCredsCollapsed)}
            onCopyScript={copyTokenScript}
            onRefreshSubdomains={loadSubdomains}
            onSelectSubdomain={(sd) => {
              setSubdomain(sd);
              setManualSubdomain('');
            }}
            onManualSubdomainChange={(sd) => {
              setManualSubdomain(sd);
              setSubdomain('');
            }}
            onProductIdChange={setProductId}
            onTokenChange={handleTokenChange}
            onDownloadDirChange={setDownloadDir}
            onLogin={handleLogin}
            onLogout={handleLogout}
          />

          {/* Download Actions Panel (only visible when authenticated) */}
          {isAuthenticated && (
            <DownloadActions
              selectedCount={selectedLessonIds.size}
              syncChecking={syncChecking}
              syncRenaming={syncRenaming}
              onDownloadMissing={downloadMissing}
              onDownloadSelected={downloadSelected}
              onRunSyncCheck={runSyncCheck}
              onRunSyncRename={runSyncRename}
            />
          )}
        </div>

        {/* Right Column: Navigation & Classes List */}
        <div className="flex-1 space-y-6">
          {downloadError && (
            <div className="flex items-start gap-3 p-4 bg-red-950/70 border border-red-500/40 rounded-xl text-red-200 shadow-lg">
              <AlertTriangle className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
              <div className="flex-1 text-sm">
                <p className="font-semibold text-red-300">Error de descarga / Espacio en disco</p>
                <p className="text-xs text-red-200/90 mt-1">{downloadError}</p>
              </div>
              <button
                type="button"
                onClick={() => setDownloadError(null)}
                className="text-red-400 hover:text-red-200 transition cursor-pointer"
                aria-label="Cerrar alerta"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}
          {loading && (
            <div className="flex flex-col items-center justify-center py-20 bg-slate-900 border border-slate-800 rounded-xl">
              <div className="w-12 h-12 border-4 border-slate-800 border-t-brand-500 rounded-full animate-spin mb-4"></div>
              <p className="text-sm text-slate-400 font-medium">Fetching course navigation from Hotmart...</p>
            </div>
          )}

          {!isAuthenticated && !loading && (
            <div className="flex flex-col items-center justify-center py-24 bg-slate-900/50 border border-dashed border-slate-800 rounded-xl text-center px-4">
              <div className="w-16 h-16 bg-slate-900 rounded-full border border-slate-800 flex items-center justify-center text-slate-500 mb-4">
                <Lock className="w-8 h-8" />
              </div>
              <h3 className="font-semibold text-lg text-white mb-1">Enter your credentials</h3>
              <p className="text-sm text-slate-400 max-w-sm">Enter your Hotmart subdomain and Bearer Token to access and manage your course downloads.</p>
            </div>
          )}

          {isAuthenticated && !loading && (
            <>
              {/* Tab Selector */}
              <div className="flex items-center border-b border-slate-800 space-x-2">
                <button 
                  onClick={() => setActiveTab('modules')}
                  className={`py-2.5 px-4 text-sm font-semibold border-b-2 flex items-center gap-2 transition cursor-pointer ${
                    activeTab === 'modules' 
                      ? 'border-brand-500 text-brand-500 font-bold' 
                      : 'border-transparent text-slate-400 hover:text-white'
                  }`}
                >
                  <ListVideo className="w-4 h-4" />
                  Modules & Classes
                </button>
                <button 
                  onClick={() => setActiveTab('audit')}
                  className={`py-2.5 px-4 text-sm font-semibold border-b-2 flex items-center gap-2 transition cursor-pointer ${
                    activeTab === 'audit' 
                      ? 'border-brand-500 text-brand-500 font-bold' 
                      : 'border-transparent text-slate-400 hover:text-white'
                  }`}
                >
                  <FileSearch className="w-4 h-4" />
                  Disk vs Web Audit
                </button>
                <button 
                  onClick={() => setActiveTab('logs')}
                  className={`py-2.5 px-4 text-sm font-semibold border-b-2 flex items-center gap-2 transition cursor-pointer ${
                    activeTab === 'logs' 
                      ? 'border-brand-500 text-brand-500 font-bold' 
                      : 'border-transparent text-slate-400 hover:text-white'
                  }`}
                >
                  <Terminal className="w-4 h-4" />
                  Logs
                </button>
              </div>

              {/* Modules View */}
              {activeTab === 'modules' && (
                <ModuleList
                  modules={modules}
                  selectedLessonIds={selectedLessonIds}
                  activeDownloads={activeDownloads}
                  expandedModules={expandedModules}
                  sortOrder={sortOrder}
                  onToggleModule={toggleModule}
                  onSelectLesson={handleSelectLesson}
                  onSelectAll={selectAll}
                  onSelectMissing={selectMissing}
                  onDeselectAll={deselectAll}
                  onToggleSort={() => setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc')}
                  onSelectAllInModule={selectAllInModule}
                  onDeselectAllInModule={deselectAllInModule}
                />
              )}

              {/* Disk vs Web Audit View */}
              {activeTab === 'audit' && (
                <AuditViewer
                  auditOutput={auditOutput}
                  actionsReport={actionsReport}
                  syncChecking={syncChecking}
                  syncRenaming={syncRenaming}
                  onRunSyncCheck={runSyncCheck}
                  onRunSyncRename={runSyncRename}
                />
              )}

              {/* Logs View */}
              {activeTab === 'logs' && (
                <LogsViewer
                  logs={logs}
                  onRefreshLogs={fetchLogs}
                />
              )}
            </>
          )}
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-900 bg-slate-950/80 py-4 text-center text-xs text-slate-500 mt-auto">
        Developed in React & TypeScript | Connected to FastAPI Backend
      </footer>
    </div>
  );
}
