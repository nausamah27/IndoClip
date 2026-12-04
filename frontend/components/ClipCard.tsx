'use client';

import React, { useState, useEffect, useRef } from 'react';
import {
  Flame,
  Download,
  Copy,
  Edit3,
  Check,
  Play,
  Pause,
  Volume2,
  VolumeX,
  Loader2,
  ShieldCheck,
  Heart,
  MessageCircle,
  Bookmark,
  Share2,
  Music2,
  Zap,
  RefreshCw,
  Scissors,
  AlertTriangle,
  ChevronUp
} from 'lucide-react';
import { ClipResultItem, SubtitleColor, SubtitleStyle, WordTiming } from '../types';
import { getFullMediaUrl, fetchBlobWithNgrokBypass, apiFetch } from '../utils/api';

interface ClipCardProps {
  clip: ClipResultItem;
  jobId: string;
  onClipUpdated: (updated: ClipResultItem) => void;
}

export const ClipCard: React.FC<ClipCardProps> = ({ clip, jobId, onClipUpdated }) => {
  const [isPlaying, setIsPlaying] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [showSafeZone, setShowSafeZone] = useState(false);
  const [showEditor, setShowEditor] = useState(false);
  const [copiedCaption, setCopiedCaption] = useState(false);

  // Media blob & expired-session fallback state
  const [videoBlobUrl, setVideoBlobUrl] = useState<string>('');
  const [posterBlobUrl, setPosterBlobUrl] = useState<string>('');
  const [isLoadingMedia, setIsLoadingMedia] = useState(false);
  const [mediaUnavailable, setMediaUnavailable] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);

  // Mini Editor state (Feature 4)
  const [editStartTime, setEditStartTime] = useState<number>(clip.start_time);
  const [editEndTime, setEditEndTime] = useState<number>(clip.end_time);
  const [editHookBanner, setEditHookBanner] = useState<string>(clip.hook_banner || '');
  const [editSubtitleStyle, setEditSubtitleStyle] = useState<SubtitleStyle>(
    ((clip.subtitle_style as SubtitleStyle) || 'hormozi')
  );
  const [editSubtitleColor, setEditSubtitleColor] = useState<SubtitleColor>(
    ((clip.subtitle_color as SubtitleColor) || 'OPUS_GREEN')
  );
  const [editWords, setEditWords] = useState<WordTiming[]>(clip.corrected_words || []);
  const [isReRendering, setIsReRendering] = useState(false);
  const [editorError, setEditorError] = useState('');
  const [editorSuccess, setEditorSuccess] = useState('');

  const videoRef = useRef<HTMLVideoElement>(null);

  // Sinkronkan state editor saat clip berubah
  useEffect(() => {
    setEditStartTime(clip.start_time);
    setEditEndTime(clip.end_time);
    setEditHookBanner(clip.hook_banner || '');
    setEditSubtitleStyle((clip.subtitle_style as SubtitleStyle) || 'hormozi');
    setEditSubtitleColor((clip.subtitle_color as SubtitleColor) || 'OPUS_GREEN');
    setEditWords(clip.corrected_words || []);
  }, [clip]);

  // Ambil video dan poster sebagai Blob dengan header ngrok-skip-browser-warning
  useEffect(() => {
    let isMounted = true;
    let createdVideoUrl = '';
    let createdPosterUrl = '';

    const loadMediaBlobs = async () => {
      setIsLoadingMedia(true);
      setMediaUnavailable(false);
      setVideoBlobUrl('');
      setPosterBlobUrl('');

      let videoLoaded = false;
      try {
        if (clip.video_url) {
          createdVideoUrl = await fetchBlobWithNgrokBypass(clip.video_url);
          if (isMounted) {
            setVideoBlobUrl(createdVideoUrl);
            videoLoaded = true;
          }
        }
      } catch (e) {
        console.warn('Gagal memuat video blob dari backend:', e);
      }

      try {
        if (clip.thumbnail_url) {
          createdPosterUrl = await fetchBlobWithNgrokBypass(clip.thumbnail_url);
          if (isMounted) setPosterBlobUrl(createdPosterUrl);
        }
      } catch {
        // Abaikan error thumbnail
      } finally {
        if (isMounted) {
          setIsLoadingMedia(false);
          if (!videoLoaded) {
            setMediaUnavailable(true);
          }
        }
      }
    };

    loadMediaBlobs();

    return () => {
      isMounted = false;
      if (createdVideoUrl) URL.revokeObjectURL(createdVideoUrl);
      if (createdPosterUrl) URL.revokeObjectURL(createdPosterUrl);
    };
  }, [clip.video_url, clip.thumbnail_url]);

  const togglePlay = () => {
    if (!videoRef.current || mediaUnavailable) return;
    if (isPlaying) {
      videoRef.current.pause();
      setIsPlaying(false);
    } else {
      videoRef.current.play().catch(() => {});
      setIsPlaying(true);
    }
  };

  const toggleMute = () => {
    if (!videoRef.current) return;
    videoRef.current.muted = !isMuted;
    setIsMuted(!isMuted);
  };

  const handleCopyCaption = () => {
    const textToCopy = `${clip.title}\n\n${clip.social_caption}`;
    navigator.clipboard.writeText(textToCopy);
    setCopiedCaption(true);
    setTimeout(() => setCopiedCaption(false), 2500);
  };

  const handleDownload = async () => {
    try {
      setIsDownloading(true);
      let blobUrl = videoBlobUrl;
      if (!blobUrl && clip.video_url) {
        blobUrl = await fetchBlobWithNgrokBypass(clip.video_url);
      }
      if (blobUrl) {
        const link = document.createElement('a');
        link.href = blobUrl;
        link.download = `${clip.clip_id}.mp4`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
      } else {
        window.open(getFullMediaUrl(clip.video_url), '_blank');
      }
    } catch (e) {
      console.error('Download via blob gagal:', e);
      setMediaUnavailable(true);
    } finally {
      setIsDownloading(false);
    }
  };

  const handleWordEdit = (wordIdx: number, newVal: string) => {
    setEditWords((prev) =>
      prev.map((w, idx) => (idx === wordIdx ? { ...w, word: newVal } : w))
    );
  };

  const handleSaveAndRerender = async () => {
    if (editEndTime <= editStartTime + 0.5) {
      setEditorError('End Time harus minimal 0.5 detik lebih besar dari Start Time.');
      return;
    }

    setIsReRendering(true);
    setEditorError('');
    setEditorSuccess('');

    try {
      const res = await apiFetch('/api/rerender-clip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: jobId,
          clip_index: clip.index,
          start_time: Number(editStartTime.toFixed(1)),
          end_time: Number(editEndTime.toFixed(1)),
          hook_banner: editHookBanner.trim().toUpperCase(),
          subtitle_style: editSubtitleStyle,
          subtitle_color: editSubtitleColor,
          corrected_words: editWords,
        }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Gagal re-render klip (HTTP ${res.status}).`);
      }

      const data = await res.json();
      onClipUpdated(data.clip);
      setEditorSuccess('Klip berhasil di-render ulang!');
      setTimeout(() => setEditorSuccess(''), 3000);
    } catch (err: any) {
      setEditorError(
        err.message || 'Gagal terhubung ke backend. Pastikan sesi server masih aktif.'
      );
    } finally {
      setIsReRendering(false);
    }
  };

  const getViralityColor = (score: number) => {
    if (score >= 90) return 'text-salmon border-salmon bg-salmon/10';
    if (score >= 80) return 'text-green-400 border-green-500 bg-green-500/10';
    return 'text-yellow-400 border-yellow-500 bg-yellow-500/10';
  };

  const isLandscape = clip.aspect_ratio === '16:9';
  const minTrimBound = Math.max(
    0,
    Number(((clip.orig_start_time ?? clip.start_time) - 1.5).toFixed(1))
  );
  const maxTrimBound = Number(((clip.orig_end_time ?? clip.end_time) + 1.5).toFixed(1));

  return (
    <div className="glass-card rounded-3xl p-5 sm:p-6 transition-all duration-300 flex flex-col gap-6 hover:shadow-2xl hover:shadow-salmon/10">
      <div className="flex flex-col md:flex-row gap-6">
        {/* Video Preview Player + Safe-Zone Overlay Toggle */}
        <div
          className={`w-full ${
            isLandscape ? 'md:w-[340px]' : 'md:w-[280px]'
          } flex-shrink-0 flex flex-col items-center space-y-2.5`}
        >
          <div
            className={`relative ${
              isLandscape ? 'aspect-video max-w-[340px]' : 'aspect-[9/16] max-w-[280px]'
            } w-full bg-black rounded-2xl overflow-hidden shadow-2xl border border-dark-border group`}
          >
            {isLoadingMedia && !videoBlobUrl && (
              <div className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-black/75 backdrop-blur-sm space-y-2">
                <Loader2 className="w-7 h-7 text-salmon animate-spin" />
                <span className="text-[11px] text-gray-300 font-medium">Memuat Video...</span>
              </div>
            )}

            {mediaUnavailable ? (
              <div className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-dark-bg/95 p-5 text-center space-y-3">
                <div className="p-3 rounded-2xl bg-yellow-500/10 border border-yellow-500/30 text-yellow-400">
                  <AlertTriangle className="w-6 h-6" />
                </div>
                <div>
                  <p className="text-xs font-bold text-white">Video Preview Tidak Tersedia</p>
                  <p className="text-[11px] text-gray-400 mt-1 leading-relaxed">
                    Sesi backend Kaggle/Colab telah berakhir atau file sementara sudah dihapus. Metadata, transkrip, timestamp, dan caption tetap aman dan siap disalin.
                  </p>
                </div>
              </div>
            ) : (
              <video
                ref={videoRef}
                src={videoBlobUrl || undefined}
                poster={posterBlobUrl || undefined}
                playsInline
                loop
                onPlay={() => setIsPlaying(true)}
                onPause={() => setIsPlaying(false)}
                onError={() => {
                  if (!isLoadingMedia && !videoBlobUrl) {
                    setMediaUnavailable(true);
                  }
                }}
                className="w-full h-full object-cover cursor-pointer"
                onClick={togglePlay}
              />
            )}

            {/* Top Hook Banner Badge */}
            {clip.hook_banner && !mediaUnavailable && (
              <div className="absolute top-3 inset-x-3 z-10 pointer-events-none">
                <div className="px-2.5 py-1.5 rounded-lg bg-black/75 backdrop-blur-md border border-salmon/40 text-center">
                  <span className="text-[11px] font-black text-white tracking-wider uppercase">
                    🔥 {clip.hook_banner} 🔥
                  </span>
                </div>
              </div>
            )}

            {/* TikTok / Reels Safe-Zone Overlay */}
            {showSafeZone && !mediaUnavailable && (
              <div className="absolute inset-0 z-20 pointer-events-none select-none">
                {/* Top Header Safe Zone (Notch / Following-For You) */}
                <div className="absolute top-0 inset-x-0 h-[12%] bg-red-500/20 border-b border-dashed border-red-400/80 flex items-center justify-center">
                  <span className="text-[9px] font-bold uppercase tracking-wider text-red-200 bg-black/60 px-1.5 py-0.5 rounded">
                    Area Tab / Status HP
                  </span>
                </div>

                {/* Right Icons Area (Like / Comment / Bookmark / Share) */}
                <div className="absolute right-0 bottom-[14%] w-[20%] h-[48%] bg-red-500/20 border-l border-t border-b border-dashed border-red-400/80 flex flex-col items-center justify-around py-2 text-white/80">
                  <div className="flex flex-col items-center gap-0.5">
                    <Heart className="w-4 h-4 fill-white/40" />
                    <span className="text-[8px]">12.4K</span>
                  </div>
                  <div className="flex flex-col items-center gap-0.5">
                    <MessageCircle className="w-4 h-4 fill-white/40" />
                    <span className="text-[8px]">342</span>
                  </div>
                  <div className="flex flex-col items-center gap-0.5">
                    <Bookmark className="w-4 h-4 fill-white/40" />
                    <span className="text-[8px]">Save</span>
                  </div>
                  <div className="flex flex-col items-center gap-0.5">
                    <Share2 className="w-4 h-4" />
                    <span className="text-[8px]">Share</span>
                  </div>
                  <div className="w-5 h-5 rounded-full bg-white/20 border border-white/50 flex items-center justify-center">
                    <Music2 className="w-2.5 h-2.5" />
                  </div>
                </div>

                {/* Bottom Caption & Music Area */}
                <div className="absolute bottom-0 left-0 right-[20%] h-[22%] bg-red-500/20 border-t border-r border-dashed border-red-400/80 p-2 flex flex-col justify-end">
                  <div className="space-y-1">
                    <div className="w-20 h-2 rounded bg-white/40" />
                    <div className="w-32 h-1.5 rounded bg-white/30" />
                    <span className="inline-block text-[9px] font-bold text-red-200 bg-black/60 px-1.5 py-0.5 rounded">
                      Area Caption & Audio
                    </span>
                  </div>
                </div>

                {/* Inner Safe Zone Box */}
                <div className="absolute top-[13%] left-[4%] right-[22%] bottom-[24%] border-2 border-dashed border-emerald-400/75 rounded-lg flex items-start justify-start p-1.5">
                  <span className="text-[9px] font-bold uppercase tracking-wider text-emerald-300 bg-emerald-950/80 border border-emerald-400/40 px-1.5 py-0.5 rounded">
                    Safe Zone Konten & Subtitle
                  </span>
                </div>
              </div>
            )}

            {/* Floating Player Controls Overlay */}
            {!mediaUnavailable && (
              <div className="absolute bottom-3 inset-x-3 z-30 flex items-center justify-between pointer-events-auto opacity-0 group-hover:opacity-100 transition-opacity bg-black/65 backdrop-blur-md p-2 rounded-xl">
                <button
                  onClick={togglePlay}
                  className="p-1.5 rounded-lg bg-white/20 hover:bg-white/30 text-white transition"
                  title={isPlaying ? 'Pause' : 'Play'}
                >
                  {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
                </button>
                <span className="text-[11px] font-mono text-gray-300">
                  {clip.duration.toFixed(1)}s
                </span>
                <button
                  onClick={toggleMute}
                  className="p-1.5 rounded-lg bg-white/20 hover:bg-white/30 text-white transition"
                  title={isMuted ? 'Unmute' : 'Mute'}
                >
                  {isMuted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
                </button>
              </div>
            )}
          </div>

          {/* Toggle Safe-Zone TikTok/Reels Button */}
          <button
            type="button"
            onClick={() => setShowSafeZone((prev) => !prev)}
            className={`w-full ${
              isLandscape ? 'max-w-[340px]' : 'max-w-[280px]'
            } flex items-center justify-center space-x-2 px-3 py-2 rounded-xl border text-xs font-semibold transition ${
              showSafeZone
                ? 'bg-emerald-500/15 border-emerald-500/50 text-emerald-300'
                : 'bg-dark-input/80 border-dark-border text-gray-300 hover:text-white hover:border-gray-600'
            }`}
          >
            <ShieldCheck className="w-4 h-4" />
            <span>Safe-Zone TikTok/Reels: {showSafeZone ? 'ON' : 'OFF'}</span>
          </button>
        </div>

        {/* Clip Metadata & Actions */}
        <div className="flex-1 flex flex-col justify-between space-y-4">
          <div>
            {/* Header & Virality Score */}
            <div className="flex flex-wrap items-start justify-between gap-3 mb-2">
              <div>
                <div className="flex flex-wrap items-center gap-2 mb-2">
                  <span className="text-[11px] font-bold uppercase tracking-wider px-2.5 py-1 rounded-md bg-salmon/15 text-salmon border border-salmon/25 inline-block">
                    Klip #{clip.index} • {clip.category}
                  </span>
                  {(clip.teaser_duration ?? 0) > 0 ? (
                    <span className="text-[11px] font-bold px-2.5 py-1 rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/30 inline-flex items-center space-x-1">
                      <Zap className="w-3 h-3" />
                      <span>Teaser Hook +{(clip.teaser_duration ?? 0).toFixed(1)}s</span>
                    </span>
                  ) : null}
                  <span className="text-[11px] font-medium px-2 py-1 rounded-md bg-dark-input text-gray-300 border border-dark-border">
                    Subtitle: {(clip.subtitle_style || 'hormozi').toUpperCase()}
                  </span>
                </div>
                <h3 className="text-lg font-bold text-white leading-snug">
                  {clip.title}
                </h3>
              </div>

              {/* Virality Score Badge */}
              <div
                className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-xl border font-black text-sm shadow-md ${getViralityColor(
                  clip.virality_score
                )}`}
              >
                <Flame className="w-4 h-4 fill-current" />
                <span>Score {clip.virality_score}/100</span>
              </div>
            </div>

            {/* Score Breakdown Pills */}
            <div className="flex flex-wrap gap-2 mt-3 text-xs">
              <span className="px-2.5 py-1 rounded-lg bg-dark-input border border-dark-border text-gray-300">
                Hook:{' '}
                <strong className="text-white">
                  {clip.score_breakdown?.hook_score || 88}
                </strong>
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-dark-input border border-dark-border text-gray-300">
                Story Flow:{' '}
                <strong className="text-white">
                  {clip.score_breakdown?.flow_score || 85}
                </strong>
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-dark-input border border-dark-border text-gray-300">
                Engagement:{' '}
                <strong className="text-white">
                  {clip.score_breakdown?.engagement_score || 90}
                </strong>
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-dark-input border border-dark-border text-gray-400 font-mono">
                ⏱ {clip.start_time.toFixed(1)}s - {clip.end_time.toFixed(1)}s ({clip.duration.toFixed(1)}s)
              </span>
            </div>

            {/* Subtitle Words Snippet Preview */}
            <div className="mt-4 p-3.5 bg-dark-input/60 rounded-xl border border-dark-border text-xs text-gray-300 leading-relaxed font-sans line-clamp-3">
              <span className="text-salmon font-bold">Subtitle Transkrip: </span>
              {(clip.corrected_words || []).map((w) => w.word).join(' ')}
            </div>

            {/* Ready-to-Post Social Caption */}
            <div className="mt-3 p-3 bg-dark-bg/80 rounded-xl border border-dark-border/80 text-xs text-gray-400">
              <span className="text-gray-200 font-semibold block mb-1">
                📱 Caption & Hashtag TikTok/Shorts:
              </span>
              <p className="line-clamp-3 italic whitespace-pre-line">{clip.social_caption}</p>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="flex flex-wrap items-center gap-3 pt-3 border-t border-dark-border">
            {/* Edit Klip Button (Mini Editor Trim & Typo) */}
            <button
              type="button"
              onClick={() => {
                setEditorError('');
                setEditorSuccess('');
                setShowEditor((prev) => !prev);
              }}
              className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl border text-xs font-semibold transition shadow-sm ${
                showEditor
                  ? 'bg-salmon/15 border-salmon text-white'
                  : 'bg-dark-input hover:bg-dark-hover border-dark-border hover:border-salmon/40 text-gray-200 hover:text-white'
              }`}
            >
              {showEditor ? (
                <ChevronUp className="w-3.5 h-3.5 text-salmon" />
              ) : (
                <Edit3 className="w-3.5 h-3.5 text-salmon" />
              )}
              <span>{showEditor ? 'Tutup Editor Klip' : 'Edit Klip'}</span>
            </button>

            {/* Copy Caption & Hashtags */}
            <button
              type="button"
              onClick={handleCopyCaption}
              className="flex items-center space-x-2 px-4 py-2.5 rounded-xl bg-dark-input hover:bg-dark-hover border border-dark-border text-xs font-semibold text-gray-200 hover:text-white transition shadow-sm"
            >
              {copiedCaption ? (
                <Check className="w-3.5 h-3.5 text-green-400" />
              ) : (
                <Copy className="w-3.5 h-3.5 text-gray-400" />
              )}
              <span>{copiedCaption ? 'Tersalin!' : 'Copy Caption & Hashtag'}</span>
            </button>

            {/* Download Final MP4 Button */}
            <button
              type="button"
              onClick={handleDownload}
              disabled={isDownloading || mediaUnavailable}
              className="flex items-center space-x-2 px-5 py-2.5 rounded-xl salmon-gradient text-xs font-bold text-white shadow-md shadow-salmon/20 hover:opacity-95 transition ml-auto disabled:opacity-40 disabled:cursor-not-allowed"
            >
              {isDownloading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Download className="w-4 h-4" />
              )}
              <span>{isDownloading ? 'Mengunduh...' : 'Download MP4'}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Lightweight Inline Mini Editor Panel (Feature 4) */}
      {showEditor && (
        <div className="mt-2 pt-5 border-t border-dark-border space-y-5 animate-fade-in">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center space-x-2">
              <Scissors className="w-4 h-4 text-salmon" />
              <h4 className="text-sm font-bold text-white">
                Mini Editor Klip — Trim Waktu & Edit Typo Subtitle
              </h4>
            </div>
            <span className="text-[11px] text-gray-400 font-mono">
              Durasi Baru: {Math.max(0, editEndTime - editStartTime).toFixed(1)}s
            </span>
          </div>

          {/* Trim Sliders & Precision 0.1s Inputs */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 bg-dark-input/60 p-4 rounded-2xl border border-dark-border">
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-semibold text-gray-300">Start Time (detik)</label>
                <input
                  type="number"
                  step={0.1}
                  min={minTrimBound}
                  max={Number((editEndTime - 0.5).toFixed(1))}
                  value={editStartTime}
                  onChange={(e) => setEditStartTime(parseFloat(e.target.value) || 0)}
                  className="w-24 px-2.5 py-1 bg-dark-card border border-dark-border rounded-lg text-xs font-mono text-white text-right focus:outline-none focus:border-salmon"
                />
              </div>
              <input
                type="range"
                step={0.1}
                min={minTrimBound}
                max={Number((editEndTime - 0.5).toFixed(1))}
                value={editStartTime}
                onChange={(e) => setEditStartTime(parseFloat(e.target.value))}
                className="w-full accent-[#FA8072] cursor-pointer"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-semibold text-gray-300">End Time (detik)</label>
                <input
                  type="number"
                  step={0.1}
                  min={Number((editStartTime + 0.5).toFixed(1))}
                  max={maxTrimBound}
                  value={editEndTime}
                  onChange={(e) => setEditEndTime(parseFloat(e.target.value) || 0)}
                  className="w-24 px-2.5 py-1 bg-dark-card border border-dark-border rounded-lg text-xs font-mono text-white text-right focus:outline-none focus:border-salmon"
                />
              </div>
              <input
                type="range"
                step={0.1}
                min={Number((editStartTime + 0.5).toFixed(1))}
                max={maxTrimBound}
                value={editEndTime}
                onChange={(e) => setEditEndTime(parseFloat(e.target.value))}
                className="w-full accent-[#FA8072] cursor-pointer"
              />
            </div>
          </div>

          {/* Hook Banner & Subtitle Style */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-300 uppercase tracking-wider mb-1.5">
                Hook Banner Atas
              </label>
              <input
                type="text"
                value={editHookBanner}
                onChange={(e) => setEditHookBanner(e.target.value.toUpperCase())}
                placeholder="RAHASIA YANG JARANG DIBAHAS!"
                className="w-full px-3.5 py-2.5 bg-dark-input border border-dark-border rounded-xl text-xs font-bold text-white focus:outline-none focus:border-salmon uppercase"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 uppercase tracking-wider mb-1.5">
                Gaya Subtitle & Highlight
              </label>
              <div className="flex flex-wrap items-center gap-2">
                {(['hormozi', 'minimal', 'none'] as SubtitleStyle[]).map((styleOpt) => (
                  <button
                    key={styleOpt}
                    type="button"
                    onClick={() => setEditSubtitleStyle(styleOpt)}
                    className={`px-3 py-2 rounded-xl border text-xs font-semibold transition ${
                      editSubtitleStyle === styleOpt
                        ? 'bg-salmon/15 border-salmon text-white'
                        : 'bg-dark-input border-dark-border text-gray-400 hover:text-white'
                    }`}
                  >
                    {styleOpt === 'hormozi'
                      ? 'Hormozi Pop'
                      : styleOpt === 'minimal'
                      ? 'Minimalis'
                      : 'Tanpa Subtitle'}
                  </button>
                ))}

                {editSubtitleStyle === 'hormozi' && (
                  <div className="flex items-center space-x-1.5 ml-1">
                    {(
                      [
                        { id: 'OPUS_GREEN', hex: '#00FF66' },
                        { id: 'SALMON_PINK', hex: '#FA8072' },
                        { id: 'CYBER_YELLOW', hex: '#FFE600' },
                      ] as { id: SubtitleColor; hex: string }[]
                    ).map((col) => (
                      <button
                        key={col.id}
                        type="button"
                        onClick={() => setEditSubtitleColor(col.id)}
                        title={col.id}
                        className={`w-6 h-6 rounded-full border-2 transition ${
                          editSubtitleColor === col.id
                            ? 'border-white scale-110'
                            : 'border-transparent opacity-60 hover:opacity-100'
                        }`}
                        style={{ backgroundColor: col.hex }}
                      />
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Per-Word Transcript Typo Editor */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="text-xs font-semibold text-gray-300 uppercase tracking-wider">
                Perbaiki Typo Transkrip Per Kata ({editWords.length} Kata)
              </label>
              <span className="text-[11px] text-gray-500">
                Klik langsung kata di bawah untuk mengedit ejaan hasil Whisper
              </span>
            </div>
            <div className="flex flex-wrap gap-2 max-h-52 overflow-y-auto p-3.5 bg-dark-input/70 rounded-2xl border border-dark-border">
              {editWords.map((w, idx) => (
                <div
                  key={idx}
                  className="flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-dark-card border border-dark-border focus-within:border-salmon text-xs"
                >
                  <input
                    type="text"
                    value={w.word}
                    onChange={(e) => handleWordEdit(idx, e.target.value)}
                    style={{ width: `${Math.max(3, w.word.length + 1)}ch` }}
                    className="bg-transparent text-white font-medium focus:outline-none min-w-[28px] max-w-[140px]"
                  />
                  <span className="text-[10px] text-gray-500 font-mono">
                    {w.start.toFixed(1)}s
                  </span>
                </div>
              ))}
            </div>
          </div>

          {editorError && (
            <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-xl text-xs text-red-400 font-medium">
              {editorError}
            </div>
          )}

          {editorSuccess && (
            <div className="p-3 bg-green-500/10 border border-green-500/30 rounded-xl text-xs text-green-400 font-medium">
              {editorSuccess}
            </div>
          )}

          <div className="flex items-center justify-end space-x-3">
            <button
              type="button"
              onClick={() => setShowEditor(false)}
              className="px-4 py-2 text-xs font-semibold text-gray-400 hover:text-white rounded-xl transition"
            >
              Tutup
            </button>
            <button
              type="button"
              disabled={isReRendering}
              onClick={handleSaveAndRerender}
              className="flex items-center space-x-2 px-5 py-2.5 rounded-xl text-xs font-bold text-white salmon-gradient shadow-lg shadow-salmon/25 hover:opacity-90 active:scale-95 transition disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${isReRendering ? 'animate-spin' : ''}`} />
              <span>
                {isReRendering ? 'Memproses Re-Render...' : 'Simpan & Re-Render Klip'}
              </span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
