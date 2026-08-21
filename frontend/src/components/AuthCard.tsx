import React from 'react';
import { 
  KeyRound, ExternalLink, ChevronUp, HelpCircle, Copy, RefreshCw, 
  Circle, LogIn 
} from 'lucide-react';
import type { SubdomainItem } from '../types';

interface AuthCardProps {
  isAuthenticated: boolean;
  isCredsCollapsed: boolean;
  isCredsFloating: boolean;
  loading: boolean;
  copiedScript: boolean;
  tokenPresent: boolean;
  hasRequiredCredentials: boolean;
  token: string;
  subdomain: string;
  manualSubdomain: string;
  productId: string;
  downloadDir: string;
  subdomains: SubdomainItem[];
  loginError: string;
  onToggleFloating: () => void;
  onToggleCollapsed: () => void;
  onCopyScript: () => void;
  onRefreshSubdomains: () => void;
  onSelectSubdomain: (sd: string) => void;
  onManualSubdomainChange: (sd: string) => void;
  onProductIdChange: (pid: string) => void;
  onTokenChange: (val: string) => void;
  onDownloadDirChange: (dir: string) => void;
  onLogin: (e: React.FormEvent) => void;
  onLogout: () => void;
}

export const AuthCard: React.FC<AuthCardProps> = ({
  isAuthenticated,
  isCredsCollapsed,
  isCredsFloating,
  loading,
  copiedScript,
  tokenPresent,
  hasRequiredCredentials,
  token,
  subdomain,
  manualSubdomain,
  productId,
  downloadDir,
  subdomains,
  loginError,
  onToggleFloating,
  onToggleCollapsed,
  onCopyScript,
  onRefreshSubdomains,
  onSelectSubdomain,
  onManualSubdomainChange,
  onProductIdChange,
  onTokenChange,
  onDownloadDirChange,
  onLogin,
  onLogout
}) => {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl shadow-2xl transition-all duration-300 flex flex-col">
      {/* Panel Header */}
      <div className="flex items-center justify-between p-5 pb-3 border-b border-slate-800 select-none cursor-default">
        <div className="flex items-center gap-2">
          <KeyRound className="w-5 h-5 text-brand-500" />
          <h2 className="font-semibold text-base text-white">Credentials</h2>
        </div>
        <div className="flex items-center gap-2">
          <button 
            onClick={onToggleFloating} 
            className={`p-1.5 rounded transition cursor-pointer ${isCredsFloating ? 'text-brand-500 bg-brand-500/10' : 'text-slate-400 hover:text-white hover:bg-slate-800'}`}
            title="Toggle Floating Mode"
          >
            <ExternalLink className="w-3.5 h-3.5" />
          </button>
          <button 
            onClick={onToggleCollapsed}
            className="text-slate-400 hover:text-white p-1.5 hover:bg-slate-800 rounded transition cursor-pointer"
            title="Collapse Panel"
          >
            <ChevronUp className={`w-3.5 h-3.5 transform transition-transform duration-200 ${isCredsCollapsed ? 'rotate-180' : ''}`} />
          </button>
        </div>
      </div>

      {/* Panel Body */}
      <div className={`p-5 pt-4 space-y-4 ${isCredsCollapsed ? 'hidden' : ''}`}>
        {!isAuthenticated ? (
          <form onSubmit={onLogin} className="space-y-4">
            {/* Script copy button & Helper */}
            <div className="p-3 bg-slate-950 rounded-lg border border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
                  <HelpCircle className="w-3.5 h-3.5 text-brand-400" /> Get Token Script
                </span>
                {copiedScript && (
                  <span className="text-[10px] text-emerald-400 font-semibold">Copied!</span>
                )}
              </div>
              <button
                type="button"
                onClick={onCopyScript}
                className="w-full py-2 px-3 bg-indigo-600/20 hover:bg-indigo-600/30 border border-indigo-500/30 text-indigo-300 hover:text-white rounded-md text-xs font-medium transition flex items-center justify-center gap-2 cursor-pointer"
              >
                <Copy className="w-3.5 h-3.5" />
                Copy Get_Token.js & View Steps
              </button>
            </div>

            {/* Subdomain Detection / Selection */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider">Subdomain</label>
                <button 
                  type="button"
                  onClick={onRefreshSubdomains}
                  className="text-[10px] text-slate-500 hover:text-brand-500 transition flex items-center gap-1 cursor-pointer"
                >
                  <RefreshCw className="w-3 h-3" /> Refresh
                </button>
              </div>
              
              <div className="flex flex-wrap gap-1.5 min-h-[32px] items-center">
                {subdomains.length === 0 ? (
                  <span className="text-xs text-slate-500 italic">No subdomains detected. Enter manually.</span>
                ) : (
                  subdomains.map(item => (
                    <button
                      key={item.subdomain}
                      type="button"
                      onClick={() => onSelectSubdomain(item.subdomain)}
                      className={`flex items-center gap-1 px-2.5 py-1 rounded-full border text-xs transition cursor-pointer ${
                        subdomain === item.subdomain
                          ? 'border-brand-500 text-brand-400 bg-brand-500/10'
                          : 'border-slate-800 text-slate-400 bg-slate-950 hover:border-slate-700'
                      }`}
                    >
                      <Circle className={`w-1.5 h-1.5 fill-current ${subdomain === item.subdomain ? 'text-brand-500' : 'text-slate-600'}`} />
                      {item.name}
                      <span className="text-[8px] opacity-60 ml-0.5 uppercase">
                        {item.source === 'config' ? 'cfg' : 'auto'}
                      </span>
                    </button>
                  ))
                )}
              </div>

              <input 
                type="text" 
                placeholder="Or enter subdomain manually..." 
                value={manualSubdomain}
                onChange={(e) => onManualSubdomainChange(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 rounded-lg px-3 py-2 text-sm text-slate-200 outline-none transition" 
              />
            </div>

            {/* Product ID (Optional) */}
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider">Product ID (Optional)</label>
              <input 
                type="text" 
                placeholder="e.g. 1234567" 
                value={productId}
                onChange={(e) => onProductIdChange(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 rounded-lg px-3 py-2 text-sm text-slate-200 outline-none transition font-mono" 
              />
            </div>

            {/* Token Field */}
            <div className="space-y-1">
              <div className="flex items-center justify-between">
                <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider">Bearer / SSO Token</label>
                {tokenPresent && (
                  <span className="text-[10px] text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/20 font-semibold animate-pulse">Pre-loaded from .env</span>
                )}
              </div>
              <textarea 
                rows={3} 
                placeholder="Paste token or config block..." 
                value={token}
                onChange={(e) => onTokenChange(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 rounded-lg px-3 py-2 text-xs text-slate-200 outline-none transition font-mono"
              />
            </div>

            {/* Download Dir Field */}
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider">Download Folder (Optional)</label>
              <input 
                type="text" 
                placeholder="e.g. /mnt/c/downloads" 
                value={downloadDir}
                onChange={(e) => onDownloadDirChange(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 rounded-lg px-3 py-2 text-sm text-slate-200 outline-none transition" 
              />
            </div>

            {/* Dynamic Red/Green Connect Button */}
            <div className="relative group">
              <button 
                type="submit"
                disabled={loading}
                title={!hasRequiredCredentials ? "enter token and subdomain" : "Click to connect and load course"}
                className={`w-full py-2.5 rounded-lg text-sm font-semibold transition text-white shadow-lg flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer ${
                  hasRequiredCredentials
                    ? 'bg-emerald-600 hover:bg-emerald-700 active:bg-emerald-800 shadow-emerald-600/20'
                    : 'bg-red-600 hover:bg-red-700 active:bg-red-800 shadow-red-600/20'
                }`}
              >
                {loading ? (
                  <RefreshCw className="w-4 h-4 animate-spin" />
                ) : (
                  <LogIn className="w-4 h-4" />
                )}
                Connect & Load Course
              </button>
              {!hasRequiredCredentials && (
                <div className="pointer-events-none absolute -top-8 left-1/2 -translate-x-1/2 opacity-0 group-hover:opacity-100 transition duration-200 bg-slate-900 text-red-300 text-[11px] font-medium px-2.5 py-1 rounded border border-red-800/80 whitespace-nowrap shadow-xl z-20">
                  enter token and subdomain
                </div>
              )}
            </div>

            {loginError && (
              <div className="text-xs text-red-400 bg-red-950/30 border border-red-900/50 p-3 rounded-lg leading-relaxed whitespace-pre-wrap">
                {loginError}
              </div>
            )}
          </form>
        ) : (
          <div className="space-y-3">
            <div className="p-3 bg-slate-950 rounded-lg border border-slate-800 space-y-1 text-xs">
              <p className="text-slate-400">Connected to subdomain:</p>
              <p className="font-semibold text-brand-400 truncate">{subdomain || manualSubdomain}</p>
              {downloadDir && (
                <>
                  <p className="text-slate-400 mt-2">Target directory:</p>
                  <p className="font-mono text-[10px] text-slate-300 break-all">{downloadDir}</p>
                </>
              )}
            </div>
            <button 
              onClick={onLogout}
              className="w-full py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-xs font-medium transition flex items-center justify-center gap-1 cursor-pointer"
            >
              Disconnect
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
