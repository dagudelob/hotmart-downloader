import React from 'react';
import { DownloadCloud, LogOut } from 'lucide-react';

interface NavbarProps {
  isAuthenticated: boolean;
  activeSubdomain: string;
  onLogout: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({ isAuthenticated, activeSubdomain, onLogout }) => {
  return (
    <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-md sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-brand-500/10 rounded-lg border border-brand-500/30 text-brand-500">
            <DownloadCloud className="w-6 h-6" />
          </div>
          <div>
            <h1 className="font-bold text-lg text-white leading-none">Hotmart Course Downloader</h1>
            <p className="text-xs text-slate-400 mt-1">Download and organize your Hotmart courses seamlessly</p>
          </div>
        </div>

        {isAuthenticated && (
          <div className="flex items-center gap-3">
            <div className="text-right hidden sm:block">
              <span className="text-[10px] uppercase tracking-wider text-slate-500 block font-semibold">Active Session</span>
              <span className="text-xs font-medium text-brand-400">{activeSubdomain}</span>
            </div>
            <button 
              onClick={onLogout}
              className="p-1.5 hover:bg-slate-800 rounded-lg text-slate-400 hover:text-red-400 transition" 
              title="Disconnect"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        )}
      </div>
    </header>
  );
};
