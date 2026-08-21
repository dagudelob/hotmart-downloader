import React from 'react';
import { X, Check, Copy } from 'lucide-react';

interface TokenScriptModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCopyScript: () => void;
}

export const TokenScriptModal: React.FC<TokenScriptModalProps> = ({
  isOpen,
  onClose,
  onCopyScript
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-xl shadow-2xl max-w-xl w-full p-6 space-y-5 relative">
        <button 
          onClick={onClose}
          className="absolute top-4 right-4 text-slate-400 hover:text-white p-1 rounded-lg hover:bg-slate-800 transition"
        >
          <X className="w-5 h-5" />
        </button>
        <div className="flex items-center gap-3">
          <div className="p-2 bg-emerald-500/10 rounded-lg border border-emerald-500/30 text-emerald-400">
            <Check className="w-6 h-6" />
          </div>
          <div>
            <h3 className="font-bold text-lg text-white">Script copied to clipboard!</h3>
            <p className="text-xs text-slate-400">Follow these steps to extract your token and course info.</p>
          </div>
        </div>

        <div className="space-y-3 text-sm text-slate-300">
          <div className="flex items-start gap-3 bg-slate-950/60 p-3 rounded-lg border border-slate-800/80">
            <span className="bg-brand-500 text-white font-bold text-xs rounded-full w-5 h-5 flex items-center justify-center flex-shrink-0 mt-0.5">1</span>
            <div>
              <p className="font-medium text-slate-200">Open Hotmart Course Player</p>
              <p className="text-xs text-slate-400">Go to your browser tab where you are logged into your Hotmart course player page.</p>
            </div>
          </div>

          <div className="flex items-start gap-3 bg-slate-950/60 p-3 rounded-lg border border-slate-800/80">
            <span className="bg-brand-500 text-white font-bold text-xs rounded-full w-5 h-5 flex items-center justify-center flex-shrink-0 mt-0.5">2</span>
            <div>
              <p className="font-medium text-slate-200">Open Developer Console</p>
              <p className="text-xs text-slate-400">Press <kbd className="bg-slate-800 px-1.5 py-0.5 rounded text-[10px]">F12</kbd> (or right click → Inspect) and switch to the <strong>Console</strong> tab.</p>
            </div>
          </div>

          <div className="flex items-start gap-3 bg-slate-950/60 p-3 rounded-lg border border-slate-800/80">
            <span className="bg-brand-500 text-white font-bold text-xs rounded-full w-5 h-5 flex items-center justify-center flex-shrink-0 mt-0.5">3</span>
            <div>
              <p className="font-medium text-slate-200">Paste & Press Enter</p>
              <p className="text-xs text-slate-400">Paste the copied script (<kbd className="bg-slate-800 px-1.5 py-0.5 rounded text-[10px]">Ctrl + V</kbd>) into the console and press <kbd className="bg-slate-800 px-1.5 py-0.5 rounded text-[10px]">Enter</kbd>.</p>
            </div>
          </div>

          <div className="flex items-start gap-3 bg-slate-950/60 p-3 rounded-lg border border-slate-800/80">
            <span className="bg-brand-500 text-white font-bold text-xs rounded-full w-5 h-5 flex items-center justify-center flex-shrink-0 mt-0.5">4</span>
            <div>
              <p className="font-medium text-slate-200">Paste Output in Web App</p>
              <p className="text-xs text-slate-400">An alert will confirm token capture. The config text is ready in your clipboard—simply paste it in the <strong>"Bearer Token or SSO Token"</strong> box below!</p>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-slate-800">
          <button
            onClick={onCopyScript}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 rounded-lg transition flex items-center gap-1.5"
          >
            <Copy className="w-3.5 h-3.5" /> Re-copy Script
          </button>
          <button
            onClick={onClose}
            className="px-4 py-1.5 bg-brand-500 hover:bg-brand-600 text-xs font-semibold text-white rounded-lg transition"
          >
            Got it
          </button>
        </div>
      </div>
    </div>
  );
};
