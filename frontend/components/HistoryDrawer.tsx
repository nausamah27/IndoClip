'use client';

import React from 'react';
import {
  History,
  Trash2,
  ExternalLink,
  Flame,
  Film,
  Clock,
  Target,
  FolderOpen
} from 'lucide-react';
import { HistoryProjectItem } from '../types';

interface HistoryDrawerProps {
  history: HistoryProjectItem[];
  activeJobId: string;
  onSelectProject: (item: HistoryProjectItem) => void;
  onDeleteProject: (jobId: string) => void;
  onClearHistory: () => void;
}

export const HistoryDrawer: React.FC<HistoryDrawerProps> = ({
  history,
  activeJobId,
  onSelectProject,
  onDeleteProject,
  onClearHistory,
}) => {
  const formatDate = (iso: string) => {
    try {
      return new Intl.DateTimeFormat('id-ID', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      }).format(new Date(iso));
    } catch {
      return iso;
    }
  };

  return (
    <div className="w-full max-w-5xl mx-auto space-y-6 animate-fade-in">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-dark-border">
        <div className="flex items-center space-x-3">
          <div className="p-2.5 rounded-2xl bg-salmon/15 border border-salmon/30 text-salmon">
            <History className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-xl font-black text-white">
              Riwayat Klip Tersimpan ({history.length}/20)
            </h2>
            <p className="text-xs text-gray-400">
              Proyek tersimpan otomatis di browser Anda. Klik proyek untuk memuat ulang klip, transkrip, & caption.
            </p>
          </div>
        </div>

        {history.length > 0 && (
          <button
            type="button"
            onClick={onClearHistory}
            className="flex items-center space-x-1.5 px-3.5 py-2 rounded-xl bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 text-xs font-semibold text-red-400 transition self-start sm:self-auto"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>Hapus Semua Riwayat</span>
          </button>
        )}
      </div>

      {history.length === 0 ? (
        <div className="glass-panel rounded-3xl p-12 text-center space-y-3">
          <div className="w-14 h-14 mx-auto rounded-2xl bg-dark-input border border-dark-border flex items-center justify-center text-gray-500">
            <FolderOpen className="w-7 h-7" />
          </div>
          <h3 className="text-base font-bold text-white">Belum Ada Riwayat Proyek</h3>
          <p className="text-xs text-gray-400 max-w-md mx-auto leading-relaxed">
            Setiap hasil kurasi klip dari Studio Generator akan tersimpan otomatis di sini (maksimal 20 proyek terakhir) agar Anda tidak kehilangan caption, transkrip, maupun hasil klip setelah refresh.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {history.map((item) => {
            const topScore = item.clips.reduce(
              (max, c) => Math.max(max, c.virality_score || 0),
              0
            );
            const isActive = item.job_id === activeJobId;

            return (
              <div
                key={item.job_id}
                className={`glass-card rounded-2xl p-5 flex flex-col justify-between space-y-4 transition-all ${
                  isActive ? 'border-salmon/60 ring-1 ring-salmon/30' : ''
                }`}
              >
                <div className="space-y-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-sm font-bold text-white line-clamp-2 leading-snug">
                      {item.video_title || 'Video YouTube Tanpa Judul'}
                    </h3>
                    {topScore > 0 && (
                      <span className="flex-shrink-0 inline-flex items-center space-x-1 px-2 py-0.5 rounded-lg bg-salmon/15 border border-salmon/30 text-salmon text-[11px] font-bold">
                        <Flame className="w-3 h-3 fill-current" />
                        <span>{topScore}</span>
                      </span>
                    )}
                  </div>

                  <a
                    href={item.youtube_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center space-x-1 text-[11px] text-gray-400 hover:text-salmon truncate max-w-full"
                  >
                    <ExternalLink className="w-3 h-3 flex-shrink-0" />
                    <span className="truncate">{item.youtube_url}</span>
                  </a>

                  <div className="flex flex-wrap gap-2 pt-1 text-[11px]">
                    <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded-md bg-dark-input border border-dark-border text-gray-300">
                      <Film className="w-3 h-3 text-salmon" />
                      <span>{item.clips.length} Klip</span>
                    </span>
                    <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded-md bg-dark-input border border-dark-border text-gray-400">
                      <Clock className="w-3 h-3" />
                      <span>{formatDate(item.updated_at || item.created_at)}</span>
                    </span>
                    {item.topic_focus && (
                      <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded-md bg-purple-500/10 border border-purple-500/30 text-purple-300">
                        <Target className="w-3 h-3" />
                        <span className="truncate max-w-[140px]">{item.topic_focus}</span>
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex items-center justify-between pt-3 border-t border-dark-border">
                  <button
                    type="button"
                    onClick={() => onDeleteProject(item.job_id)}
                    className="p-2 rounded-xl text-gray-400 hover:text-red-400 hover:bg-red-500/10 transition"
                    title="Hapus dari riwayat"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>

                  <button
                    type="button"
                    onClick={() => onSelectProject(item)}
                    className="flex items-center space-x-2 px-4 py-2 rounded-xl salmon-gradient text-xs font-bold text-white shadow-md shadow-salmon/20 hover:opacity-95 transition"
                  >
                    <FolderOpen className="w-3.5 h-3.5" />
                    <span>Buka Proyek Ini</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
