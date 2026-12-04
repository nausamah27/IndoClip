'use client';

import React, { useState } from 'react';
import {
  Youtube,
  Sparkles,
  Wand2,
  Users,
  Gamepad2,
  User,
  Palette,
  Smartphone,
  Monitor,
  Target,
  Type,
  EyeOff
} from 'lucide-react';
import { LayoutMode, AspectRatio, SubtitleColor, SubtitleStyle } from '../types';

interface ControlPanelProps {
  onStartProcess: (params: {
    youtubeUrl: string;
    topicFocus: string;
    layoutMode: LayoutMode;
    aspectRatio: AspectRatio;
    subtitleColor: SubtitleColor;
    subtitleStyle: SubtitleStyle;
  }) => void;
  isProcessing: boolean;
}

export const ControlPanel: React.FC<ControlPanelProps> = ({
  onStartProcess,
  isProcessing,
}) => {
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [topicFocus, setTopicFocus] = useState('');
  const [layoutMode, setLayoutMode] = useState<LayoutMode>('AUTO');
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>('9:16');
  const [subtitleStyle, setSubtitleStyle] = useState<SubtitleStyle>('hormozi');
  const [subtitleColor, setSubtitleColor] = useState<SubtitleColor>('OPUS_GREEN');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!youtubeUrl.trim()) return;
    onStartProcess({
      youtubeUrl: youtubeUrl.trim(),
      topicFocus: topicFocus.trim(),
      layoutMode,
      aspectRatio,
      subtitleColor,
      subtitleStyle,
    });
  };

  const handlePaste = async () => {
    try {
      const text = await navigator.clipboard.readText();
      if (text) setYoutubeUrl(text);
    } catch {
      // Fallback
    }
  };

  const layoutOptions: { id: LayoutMode; label: string; desc: string; icon: React.ReactNode }[] = [
    {
      id: 'AUTO',
      label: 'Auto Detect',
      desc: 'AI MediaPipe otomatis deteksi Podcast/Gaming/Solo',
      icon: <Wand2 className="w-4 h-4 text-salmon" />,
    },
    {
      id: 'PODCAST',
      label: 'Podcast Multi-Speaker',
      desc: 'Split-Screen 2 Wajah / Active Speaker Switching',
      icon: <Users className="w-4 h-4 text-purple-400" />,
    },
    {
      id: 'GAMING',
      label: 'Gaming Facecam',
      desc: 'Facecam Streamer atas (620px) + Gameplay bawah (1300px)',
      icon: <Gamepad2 className="w-4 h-4 text-green-400" />,
    },
    {
      id: 'SOLO',
      label: 'Solo Creator',
      desc: 'Dynamic Face Tracking halus dengan EMA smoothing',
      icon: <User className="w-4 h-4 text-blue-400" />,
    },
  ];

  const subtitleStyleOptions: {
    id: SubtitleStyle;
    label: string;
    desc: string;
    badge: string;
    icon: React.ReactNode;
  }[] = [
    {
      id: 'hormozi',
      label: 'Hormozi Pop',
      desc: 'Kapital tebal, pop-bounce & highlight warna mencolok',
      badge: 'Viral FYP',
      icon: <Sparkles className="w-4 h-4 text-yellow-400" />,
    },
    {
      id: 'minimal',
      label: 'Minimalis',
      desc: 'Teks putih bersih modern dengan bayangan halus',
      badge: 'Clean',
      icon: <Type className="w-4 h-4 text-sky-400" />,
    },
    {
      id: 'none',
      label: 'Tanpa Subtitle',
      desc: 'Ekspor video bersih tanpa burn-in subtitle',
      badge: 'Raw',
      icon: <EyeOff className="w-4 h-4 text-gray-400" />,
    },
  ];

  const colorOptions: { id: SubtitleColor; label: string; bg: string; border: string; hex: string }[] = [
    {
      id: 'OPUS_GREEN',
      label: 'Opus Green',
      bg: 'bg-[#00FF66]/20',
      border: 'border-[#00FF66]',
      hex: '#00FF66',
    },
    {
      id: 'SALMON_PINK',
      label: 'Salmon Pink',
      bg: 'bg-salmon/20',
      border: 'border-salmon',
      hex: '#FA8072',
    },
    {
      id: 'CYBER_YELLOW',
      label: 'Cyber Yellow',
      bg: 'bg-[#FFE600]/20',
      border: 'border-[#FFE600]',
      hex: '#FFE600',
    },
  ];

  return (
    <div className="w-full max-w-4xl mx-auto glass-panel p-6 sm:p-8 rounded-3xl shadow-2xl relative overflow-hidden">
      {/* Decorative gradient blur */}
      <div className="absolute -top-24 -left-24 w-60 h-60 bg-salmon/15 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-24 -right-24 w-60 h-60 bg-purple-500/10 rounded-full blur-3xl pointer-events-none" />

      <form onSubmit={handleSubmit} className="space-y-6 relative z-10">
        {/* Main URL Input Bar */}
        <div>
          <label className="block text-sm font-semibold text-gray-200 mb-2">
            Link Video YouTube (Podcast, Gaming, Reaction, Storytelling)
          </label>
          <div className="relative flex items-center">
            <div className="absolute left-4 text-red-500 pointer-events-none">
              <Youtube className="w-6 h-6" />
            </div>
            <input
              type="url"
              required
              value={youtubeUrl}
              onChange={(e) => setYoutubeUrl(e.target.value)}
              placeholder="https://www.youtube.com/watch?v=..."
              disabled={isProcessing}
              className="w-full pl-13 pr-24 py-4 bg-dark-input/90 border border-dark-border rounded-2xl text-base text-white placeholder-gray-500 focus:outline-none focus:border-salmon focus:ring-2 focus:ring-salmon/20 transition-all shadow-inner"
            />
            <button
              type="button"
              onClick={handlePaste}
              disabled={isProcessing}
              className="absolute right-3 px-3 py-1.5 bg-dark-card hover:bg-dark-hover text-xs font-medium text-gray-300 hover:text-white rounded-xl border border-dark-border transition"
            >
              Paste URL
            </button>
          </div>
        </div>

        {/* Custom Topic Focus Input (Optional) */}
        <div>
          <label className="block text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2 flex items-center space-x-2">
            <Target className="w-3.5 h-3.5 text-salmon" />
            <span>Fokus Topik / Kata Kunci (Opsional)</span>
          </label>
          <input
            type="text"
            value={topicFocus}
            onChange={(e) => setTopicFocus(e.target.value)}
            placeholder="misal: bahas gaji, investasi, atau kesalahan pemula"
            disabled={isProcessing}
            className="w-full px-4 py-3 bg-dark-input/80 border border-dark-border rounded-2xl text-sm text-white placeholder-gray-500 focus:outline-none focus:border-salmon focus:ring-2 focus:ring-salmon/20 transition-all"
          />
          <p className="text-[11px] text-gray-500 mt-1.5">
            AI akan memprioritaskan segmen pembahasan sesuai topik ini dengan tetap menjaga aturan hook 2 detik tajam.
          </p>
        </div>

        {/* Aspect Ratio Selector (9:16 vs 16:9) */}
        <div>
          <label className="block text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2.5 flex items-center justify-between">
            <span>Format Rasio Video (Aspect Ratio)</span>
            <span className="text-[11px] font-normal text-salmon font-mono">
              {aspectRatio === '9:16' ? 'Vertikal (Shorts / Reels / TikTok)' : 'Horizontal (YouTube Landscape)'}
            </span>
          </label>
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              disabled={isProcessing}
              onClick={() => setAspectRatio('9:16')}
              className={`p-3.5 rounded-2xl border text-left transition-all flex items-center space-x-3 ${
                aspectRatio === '9:16'
                  ? 'bg-dark-card border-salmon ring-1 ring-salmon/40 shadow-lg shadow-salmon/10'
                  : 'bg-dark-input/60 border-dark-border hover:border-gray-600 hover:bg-dark-card/50'
              }`}
            >
              <div className="p-2 rounded-xl bg-dark-bg border border-dark-border text-salmon">
                <Smartphone className="w-5 h-5" />
              </div>
              <div>
                <div className="flex items-center space-x-1.5">
                  <span className="text-sm font-bold text-white">9:16 Vertikal</span>
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-salmon/20 text-salmon font-semibold">Populer</span>
                </div>
                <p className="text-[11px] text-gray-400 mt-0.5">TikTok, IG Reels, YouTube Shorts (1080x1920)</p>
              </div>
            </button>

            <button
              type="button"
              disabled={isProcessing}
              onClick={() => setAspectRatio('16:9')}
              className={`p-3.5 rounded-2xl border text-left transition-all flex items-center space-x-3 ${
                aspectRatio === '16:9'
                  ? 'bg-dark-card border-salmon ring-1 ring-salmon/40 shadow-lg shadow-salmon/10'
                  : 'bg-dark-input/60 border-dark-border hover:border-gray-600 hover:bg-dark-card/50'
              }`}
            >
              <div className="p-2 rounded-xl bg-dark-bg border border-dark-border text-blue-400">
                <Monitor className="w-5 h-5" />
              </div>
              <div>
                <div className="flex items-center space-x-1.5">
                  <span className="text-sm font-bold text-white">16:9 Horizontal</span>
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-400 font-semibold">Landscape</span>
                </div>
                <p className="text-[11px] text-gray-400 mt-0.5">YouTube Standar, Web Video, Facebook (1920x1080)</p>
              </div>
            </button>
          </div>
        </div>

        {/* Layout Mode Selector (Hanya aktif untuk mode Vertikal 9:16) */}
        {aspectRatio === '9:16' && (
          <div>
            <label className="block text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2.5">
              Pilih Mode Reframing Video 9:16
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {layoutOptions.map((opt) => {
                const isSelected = layoutMode === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    disabled={isProcessing}
                    onClick={() => setLayoutMode(opt.id)}
                    className={`p-3.5 rounded-2xl border text-left transition-all relative ${
                      isSelected
                        ? 'bg-dark-card border-salmon ring-1 ring-salmon/40 shadow-lg shadow-salmon/10'
                        : 'bg-dark-input/60 border-dark-border hover:border-gray-600 hover:bg-dark-card/50'
                    }`}
                  >
                    <div className="flex items-center space-x-2.5 mb-1.5">
                      <div className="p-1.5 rounded-lg bg-dark-bg border border-dark-border">
                        {opt.icon}
                      </div>
                      <span className="text-xs font-bold text-white">{opt.label}</span>
                    </div>
                    <p className="text-[11px] text-gray-400 leading-relaxed line-clamp-2">
                      {opt.desc}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Preset Gaya Subtitle */}
        <div>
          <label className="block text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2.5 flex items-center space-x-2">
            <Type className="w-3.5 h-3.5 text-salmon" />
            <span>Gaya Subtitle</span>
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {subtitleStyleOptions.map((opt) => {
              const isSelected = subtitleStyle === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  disabled={isProcessing}
                  onClick={() => setSubtitleStyle(opt.id)}
                  className={`p-3.5 rounded-2xl border text-left transition-all ${
                    isSelected
                      ? 'bg-dark-card border-salmon ring-1 ring-salmon/40 shadow-lg shadow-salmon/10'
                      : 'bg-dark-input/60 border-dark-border hover:border-gray-600 hover:bg-dark-card/50'
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <div className="flex items-center space-x-2">
                      <div className="p-1.5 rounded-lg bg-dark-bg border border-dark-border">
                        {opt.icon}
                      </div>
                      <span className="text-xs font-bold text-white">{opt.label}</span>
                    </div>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-white/5 text-gray-300 border border-white/10">
                      {opt.badge}
                    </span>
                  </div>
                  <p className="text-[11px] text-gray-400 leading-relaxed">
                    {opt.desc}
                  </p>
                </button>
              );
            })}
          </div>
        </div>

        {/* Subtitle Highlight Color Selector (Aktif untuk Hormozi Pop) */}
        {subtitleStyle === 'hormozi' && (
          <div>
            <label className="block text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2.5 flex items-center space-x-2">
              <Palette className="w-3.5 h-3.5 text-salmon" />
              <span>Warna Highlight Subtitle Hormozi Pop (.ass)</span>
            </label>
            <div className="flex flex-wrap gap-3">
              {colorOptions.map((col) => {
                const isSelected = subtitleColor === col.id;
                return (
                  <button
                    key={col.id}
                    type="button"
                    disabled={isProcessing}
                    onClick={() => setSubtitleColor(col.id)}
                    className={`flex items-center space-x-2.5 px-4 py-2 rounded-xl border text-xs font-semibold transition-all ${
                      isSelected
                        ? `${col.bg} ${col.border} text-white ring-1 ring-white/20 shadow-md`
                        : 'bg-dark-input/60 border-dark-border text-gray-400 hover:text-white'
                    }`}
                  >
                    <span
                      className="w-3 h-3 rounded-full border border-black/40 shadow-sm"
                      style={{ backgroundColor: col.hex }}
                    />
                    <span>{col.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* CTA Button */}
        <div className="pt-2">
          <button
            type="submit"
            disabled={isProcessing || !youtubeUrl.trim()}
            className={`w-full py-4 rounded-2xl text-base font-bold text-white shadow-xl transition-all flex items-center justify-center space-x-3 ${
              isProcessing || !youtubeUrl.trim()
                ? 'bg-gray-800 text-gray-500 cursor-not-allowed border border-gray-700'
                : 'salmon-gradient hover:opacity-95 shadow-salmon/30 hover:shadow-salmon/50 active:scale-[0.99] cursor-pointer'
            }`}
          >
            <Sparkles className="w-5 h-5 text-white animate-spin-slow" />
            <span>
              {isProcessing
                ? 'Sedang Memproses Pipeline AI...'
                : `Generate Klip Viral (${aspectRatio === '9:16' ? 'Vertikal 9:16' : 'Horizontal 16:9'}) Sekarang`}
            </span>
          </button>
        </div>
      </form>
    </div>
  );
};
