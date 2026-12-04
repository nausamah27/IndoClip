'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Navbar } from '../components/Navbar';
import { ControlPanel } from '../components/ControlPanel';
import { PipelineTracker } from '../components/PipelineTracker';
import { ClipCard } from '../components/ClipCard';
import { HistoryDrawer } from '../components/HistoryDrawer';
import {
  LayoutMode,
  AspectRatio,
  SubtitleColor,
  SubtitleStyle,
  ClipResultItem,
  PipelineProgressEvent,
  HistoryProjectItem
} from '../types';
import { Sparkles, CheckCircle2, History, Wand2 } from 'lucide-react';
import { getApiBase, apiFetch } from '../utils/api';

const HISTORY_STORAGE_KEY = 'INDOCLIP_HISTORY_V1';
const MAX_HISTORY_ITEMS = 20;

export default function Home() {
  const [apiKey, setApiKey] = useState('');
  const [activeTab, setActiveTab] = useState<'studio' | 'history'>('studio');
  const [isProcessing, setIsProcessing] = useState(false);
  const [currentJobId, setCurrentJobId] = useState('');
  const [currentYoutubeUrl, setCurrentYoutubeUrl] = useState('');
  const [currentTopicFocus, setCurrentTopicFocus] = useState<string | null>(null);
  const [currentAspectRatio, setCurrentAspectRatio] = useState<AspectRatio>('9:16');
  const [currentSubtitleStyle, setCurrentSubtitleStyle] = useState<SubtitleStyle>('hormozi');
  const [progress, setProgress] = useState(0);
  const [currentStage, setCurrentStage] = useState('');
  const [statusMessage, setStatusMessage] = useState('');
  const [logs, setLogs] = useState<PipelineProgressEvent[]>([]);
  const [clips, setClips] = useState<ClipResultItem[]>([]);
  const [videoTitle, setVideoTitle] = useState('');
  const [isCompleted, setIsCompleted] = useState(false);
  const [isError, setIsError] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [history, setHistory] = useState<HistoryProjectItem[]>([]);

  const pollingRef = useRef<NodeJS.Timeout | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);

  const readHistoryFromStorage = (): HistoryProjectItem[] => {
    try {
      const raw = localStorage.getItem(HISTORY_STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed.slice(0, MAX_HISTORY_ITEMS) : [];
    } catch {
      return [];
    }
  };

  const upsertProjectHistory = useCallback((project: HistoryProjectItem) => {
    if (!project.job_id || !project.clips || project.clips.length === 0) return;
    setHistory((prev) => {
      const base = prev.length > 0 ? prev : readHistoryFromStorage();
      const existing = base.find((item) => item.job_id === project.job_id);
      const merged: HistoryProjectItem = {
        ...project,
        created_at: existing?.created_at || project.created_at || new Date().toISOString(),
        updated_at: new Date().toISOString(),
      };
      const next = [merged, ...base.filter((item) => item.job_id !== project.job_id)].slice(
        0,
        MAX_HISTORY_ITEMS
      );
      try {
        localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Abaikan quota error
      }
      return next;
    });
  }, []);

  // Load API Key, riwayat persisten, & cek job aktif dari localStorage saat refresh halaman
  useEffect(() => {
    const savedKey = localStorage.getItem('GEMINI_API_KEY');
    if (savedKey) setApiKey(savedKey);

    const savedHistory = readHistoryFromStorage();
    setHistory(savedHistory);

    const savedJobId = localStorage.getItem('CURRENT_JOB_ID');
    if (savedJobId) {
      apiFetch(`/api/jobs/${savedJobId}`)
        .then((res) => (res.ok ? res.json() : null))
        .then((jobData) => {
          if (jobData && (jobData.status === 'PROCESSING' || jobData.status === 'COMPLETED')) {
            setCurrentJobId(savedJobId);
            setCurrentYoutubeUrl(jobData.youtube_url || '');
            setCurrentTopicFocus(jobData.topic_focus || null);
            setCurrentAspectRatio((jobData.aspect_ratio as AspectRatio) || '9:16');
            setCurrentSubtitleStyle((jobData.subtitle_style as SubtitleStyle) || 'hormozi');
            setProgress(jobData.progress || 0);
            setCurrentStage(jobData.current_stage || '');
            setStatusMessage(jobData.message || '');
            if (jobData.video_title) setVideoTitle(jobData.video_title);

            if (jobData.status === 'PROCESSING') {
              setIsProcessing(true);
              startTracking(savedJobId);
            } else if (jobData.status === 'COMPLETED') {
              const loadedClips = jobData.clips || [];
              setIsCompleted(true);
              setClips(loadedClips);
              upsertProjectHistory({
                job_id: savedJobId,
                video_title: jobData.video_title || 'Video YouTube',
                youtube_url: jobData.youtube_url || '',
                topic_focus: jobData.topic_focus || null,
                aspect_ratio: jobData.aspect_ratio || '9:16',
                subtitle_style: jobData.subtitle_style || 'hormozi',
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
                clips: loadedClips,
              });
            }
          } else {
            // Fallback graceful: muat dari riwayat localStorage jika sesi backend sudah habis
            const cachedProject = savedHistory.find((h) => h.job_id === savedJobId);
            if (cachedProject) {
              setCurrentJobId(cachedProject.job_id);
              setCurrentYoutubeUrl(cachedProject.youtube_url);
              setCurrentTopicFocus(cachedProject.topic_focus || null);
              setCurrentAspectRatio((cachedProject.aspect_ratio as AspectRatio) || '9:16');
              setCurrentSubtitleStyle((cachedProject.subtitle_style as SubtitleStyle) || 'hormozi');
              setVideoTitle(cachedProject.video_title);
              setClips(cachedProject.clips);
              setIsCompleted(true);
            } else {
              localStorage.removeItem('CURRENT_JOB_ID');
            }
            setIsProcessing(false);
          }
        })
        .catch(() => {
          const cachedProject = savedHistory.find((h) => h.job_id === savedJobId);
          if (cachedProject) {
            setCurrentJobId(cachedProject.job_id);
            setCurrentYoutubeUrl(cachedProject.youtube_url);
            setCurrentTopicFocus(cachedProject.topic_focus || null);
            setCurrentAspectRatio((cachedProject.aspect_ratio as AspectRatio) || '9:16');
            setCurrentSubtitleStyle((cachedProject.subtitle_style as SubtitleStyle) || 'hormozi');
            setVideoTitle(cachedProject.video_title);
            setClips(cachedProject.clips);
            setIsCompleted(true);
          } else {
            localStorage.removeItem('CURRENT_JOB_ID');
          }
          setIsProcessing(false);
        });
    }

    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
      if (eventSourceRef.current) eventSourceRef.current.close();
    };
  }, [upsertProjectHistory]);

  const finalizeCompletedJob = useCallback(
    (jobId: string, jobData: any) => {
      const finalClips: ClipResultItem[] = jobData.clips || [];
      setIsProcessing(false);
      setIsCompleted(true);
      setClips(finalClips);
      if (jobData.video_title) setVideoTitle(jobData.video_title);
      if (jobData.youtube_url) setCurrentYoutubeUrl(jobData.youtube_url);

      upsertProjectHistory({
        job_id: jobId,
        video_title: jobData.video_title || 'Video YouTube',
        youtube_url: jobData.youtube_url || '',
        topic_focus: jobData.topic_focus || null,
        aspect_ratio: jobData.aspect_ratio || '9:16',
        subtitle_style: jobData.subtitle_style || 'hormozi',
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
        clips: finalClips,
      });
    },
    [upsertProjectHistory]
  );

  const startTracking = (jobId: string) => {
    if (pollingRef.current) clearInterval(pollingRef.current);
    if (eventSourceRef.current) eventSourceRef.current.close();

    const apiBase = getApiBase();

    // 1. Dual-Channel: Polling Fallback setiap 1.5 detik
    pollingRef.current = setInterval(async () => {
      try {
        const res = await apiFetch(`/api/jobs/${jobId}`);
        if (!res.ok) {
          if (res.status === 404) {
            setIsProcessing(false);
            setStatusMessage('Job sebelumnya sudah tidak aktif. Silakan masukkan URL dan klik Generate Klip Viral.');
            if (pollingRef.current) clearInterval(pollingRef.current);
            if (eventSourceRef.current) eventSourceRef.current.close();
            localStorage.removeItem('CURRENT_JOB_ID');
          }
          return;
        }
        const data = await res.json();

        if (data.progress > 0) setProgress(data.progress);
        if (data.current_stage) setCurrentStage(data.current_stage);
        if (data.message) setStatusMessage(data.message);
        if (data.video_title) setVideoTitle(data.video_title);

        if (data.status === 'COMPLETED') {
          if (pollingRef.current) clearInterval(pollingRef.current);
          if (eventSourceRef.current) eventSourceRef.current.close();
          finalizeCompletedJob(jobId, data);
        } else if (data.status === 'FAILED') {
          setIsProcessing(false);
          setIsError(true);
          setErrorMessage(data.error || 'Terjadi kesalahan sistem.');
          if (pollingRef.current) clearInterval(pollingRef.current);
          if (eventSourceRef.current) eventSourceRef.current.close();
        }
      } catch {
        // Abaikan error polling sementara
      }
    }, 1500);

    // 2. Real-Time Server-Sent Events (SSE)
    try {
      const sseUrl = `${apiBase}/api/progress/${jobId}?ngrok-skip-browser-warning=true`;
      const eventSource = new EventSource(sseUrl);
      eventSourceRef.current = eventSource;

      eventSource.onmessage = (event) => {
        try {
          const evtData: PipelineProgressEvent = JSON.parse(event.data);
          if (evtData.progress) setProgress(evtData.progress);
          if (evtData.stage) setCurrentStage(evtData.stage);
          if (evtData.message) setStatusMessage(evtData.message);

          setLogs((prev) => {
            if (prev.length > 0 && prev[prev.length - 1].message === evtData.message) {
              return prev;
            }
            return [...prev, evtData];
          });

          if (evtData.data?.title) {
            setVideoTitle(evtData.data.title);
          }

          if (evtData.stage === 'COMPLETED') {
            if (pollingRef.current) clearInterval(pollingRef.current);
            eventSource.close();

            apiFetch(`/api/jobs/${jobId}`)
              .then((r) => r.json())
              .then((jobData) => {
                finalizeCompletedJob(jobId, jobData);
              });
          }

          if (evtData.stage === 'ERROR') {
            setIsProcessing(false);
            setIsError(true);
            setErrorMessage(evtData.message || 'Terjadi kesalahan sistem.');
            if (pollingRef.current) clearInterval(pollingRef.current);
            eventSource.close();
          }
        } catch {
          // Keep-alive ping
        }
      };

      eventSource.onerror = () => {
        // Jika SSE terputus, polling timer tetap berjalan terus di background
      };
    } catch {
      // Fallback tetap mengandalkan polling timer
    }
  };

  const handleStartProcess = async (params: {
    youtubeUrl: string;
    topicFocus: string;
    layoutMode: LayoutMode;
    aspectRatio: AspectRatio;
    subtitleColor: SubtitleColor;
    subtitleStyle: SubtitleStyle;
  }) => {
    setActiveTab('studio');
    setIsProcessing(true);
    setIsCompleted(false);
    setIsError(false);
    setErrorMessage('');
    setProgress(5);
    setCurrentStage('INIT');
    setStatusMessage('Mengirim permintaan ke backend IndoClip Pro...');
    setLogs([]);
    setClips([]);
    setVideoTitle('');
    setCurrentYoutubeUrl(params.youtubeUrl);
    setCurrentTopicFocus(params.topicFocus || null);
    setCurrentAspectRatio(params.aspectRatio);
    setCurrentSubtitleStyle(params.subtitleStyle);

    try {
      const response = await apiFetch('/api/process', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          youtube_url: params.youtubeUrl,
          topic_focus: params.topicFocus || undefined,
          gemini_api_key: apiKey || localStorage.getItem('GEMINI_API_KEY') || undefined,
          mistral_api_key: localStorage.getItem('MISTRAL_API_KEY') || undefined,
          groq_api_key: localStorage.getItem('GROQ_API_KEY') || undefined,
          layout_mode: params.layoutMode,
          aspect_ratio: params.aspectRatio,
          subtitle_color: params.subtitleColor,
          subtitle_style: params.subtitleStyle,
          language: 'id',
        }),
      });

      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.detail || 'Gagal memulai pipeline pemrosesan.');
      }

      const data = await response.json();
      const jobId = data.job_id;
      setCurrentJobId(jobId);
      localStorage.setItem('CURRENT_JOB_ID', jobId);

      startTracking(jobId);
    } catch (err: any) {
      setIsProcessing(false);
      setIsError(true);
      const apiBase = getApiBase();
      if (err.name === 'TypeError' || err.message === 'Failed to fetch') {
        setErrorMessage(
          `Gagal terhubung ke backend (${apiBase}). Pastikan server backend / Ngrok di Colab atau Kaggle sedang aktif.`
        );
      } else {
        setErrorMessage(err.message || 'Gagal terhubung ke server backend.');
      }
    }
  };

  const handleClipUpdated = (updatedClip: ClipResultItem) => {
    setClips((prevClips) => {
      const updatedList = prevClips.map((c) =>
        c.clip_id === updatedClip.clip_id ? updatedClip : c
      );

      if (currentJobId) {
        upsertProjectHistory({
          job_id: currentJobId,
          video_title: videoTitle || 'Video YouTube',
          youtube_url: currentYoutubeUrl,
          topic_focus: currentTopicFocus,
          aspect_ratio: currentAspectRatio,
          subtitle_style: currentSubtitleStyle,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          clips: updatedList,
        });
      }
      return updatedList;
    });
  };

  const handleSelectHistoryProject = (item: HistoryProjectItem) => {
    if (pollingRef.current) clearInterval(pollingRef.current);
    if (eventSourceRef.current) eventSourceRef.current.close();

    setIsProcessing(false);
    setIsError(false);
    setErrorMessage('');
    setIsCompleted(true);
    setCurrentJobId(item.job_id);
    setCurrentYoutubeUrl(item.youtube_url);
    setCurrentTopicFocus(item.topic_focus || null);
    setCurrentAspectRatio((item.aspect_ratio as AspectRatio) || '9:16');
    setCurrentSubtitleStyle((item.subtitle_style as SubtitleStyle) || 'hormozi');
    setVideoTitle(item.video_title);
    setClips(item.clips || []);
    setLogs([]);
    localStorage.setItem('CURRENT_JOB_ID', item.job_id);
    setActiveTab('studio');
  };

  const handleDeleteHistoryProject = (jobId: string) => {
    setHistory((prev) => {
      const next = prev.filter((item) => item.job_id !== jobId);
      localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(next));
      return next;
    });
  };

  const handleClearHistory = () => {
    setHistory([]);
    localStorage.removeItem(HISTORY_STORAGE_KEY);
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar apiKey={apiKey} setApiKey={setApiKey} />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-14">
        {/* Hero Section */}
        <div className="text-center max-w-3xl mx-auto mb-10">
          <div className="inline-flex items-center space-x-2 px-3.5 py-1.5 rounded-full bg-salmon/10 border border-salmon/25 text-salmon text-xs font-semibold mb-6">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Kloningan 100% Fitur OpusClip Khusus Kreator Indonesia</span>
          </div>

          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black text-white tracking-tight leading-tight">
            Potong Video Panjang Jadi{' '}
            <span className="salmon-text-gradient">Shorts & TikTok Viral</span>
          </h1>

          <p className="mt-5 text-base sm:text-lg text-gray-400 max-w-2xl mx-auto leading-relaxed">
            Otomatis deteksi tawa & klimaks audio, transkripsi gaul Bahasa Indonesia, non-linear teaser hook, kurasi topik kustom, dan reframing cerdas MediaPipe.
          </p>

          {/* Navigation Tabs: Studio Generator vs Riwayat Klip */}
          <div className="inline-flex items-center p-1.5 rounded-2xl bg-dark-card border border-dark-border mt-8 shadow-lg">
            <button
              type="button"
              onClick={() => setActiveTab('studio')}
              className={`flex items-center space-x-2 px-5 py-2.5 rounded-xl text-xs font-bold transition-all ${
                activeTab === 'studio'
                  ? 'salmon-gradient text-white shadow-md shadow-salmon/25'
                  : 'text-gray-400 hover:text-white'
              }`}
            >
              <Wand2 className="w-4 h-4" />
              <span>Studio Generator</span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('history')}
              className={`flex items-center space-x-2 px-5 py-2.5 rounded-xl text-xs font-bold transition-all ${
                activeTab === 'history'
                  ? 'salmon-gradient text-white shadow-md shadow-salmon/25'
                  : 'text-gray-400 hover:text-white'
              }`}
            >
              <History className="w-4 h-4" />
              <span>Riwayat Klip</span>
              <span
                className={`px-1.5 py-0.5 rounded-md text-[10px] font-extrabold ${
                  activeTab === 'history'
                    ? 'bg-black/25 text-white'
                    : 'bg-dark-input text-salmon border border-salmon/30'
                }`}
              >
                {history.length}
              </span>
            </button>
          </div>
        </div>

        {activeTab === 'history' ? (
          <HistoryDrawer
            history={history}
            activeJobId={currentJobId}
            onSelectProject={handleSelectHistoryProject}
            onDeleteProject={handleDeleteHistoryProject}
            onClearHistory={handleClearHistory}
          />
        ) : (
          <>
            {/* Control Panel */}
            <ControlPanel
              onStartProcess={handleStartProcess}
              isProcessing={isProcessing}
            />

            {/* Pipeline Tracker */}
            {(isProcessing || isError || (isCompleted && logs.length > 0)) && (
              <PipelineTracker
                progress={progress}
                currentStage={currentStage}
                message={statusMessage}
                logs={logs}
                isCompleted={isCompleted}
                isError={isError}
                errorMessage={errorMessage}
              />
            )}

            {/* Results Section */}
            {clips.length > 0 && (
              <div className="mt-14 sm:mt-18">
                <div className="flex flex-col sm:flex-row sm:items-end justify-between mb-8 pb-4 border-b border-dark-border gap-4">
                  <div>
                    <span className="text-xs font-bold text-salmon tracking-wider uppercase">
                      Hasil Kurasi Video Viral
                    </span>
                    <h2 className="text-2xl sm:text-3xl font-black text-white mt-1">
                      {videoTitle || 'Daftar Klip Viral IndoClip Pro'}
                    </h2>
                    <p className="text-xs text-gray-400 mt-1">
                      Ditemukan {clips.length} klip berpotensi tinggi dengan hook kuat & alur cerita utuh.
                      {currentTopicFocus ? ` • Fokus Topik: "${currentTopicFocus}"` : ''}
                    </p>
                  </div>

                  <div className="flex items-center space-x-2 text-xs font-medium text-gray-300">
                    <CheckCircle2 className="w-4 h-4 text-green-400" />
                    <span>
                      {currentAspectRatio === '16:9'
                        ? 'Format 1920x1080 Horizontal 16:9 Siap Ekspor'
                        : 'Format 1080x1920 Vertikal 9:16 Siap Ekspor'}
                    </span>
                  </div>
                </div>

                {/* Clips List */}
                <div className="space-y-6">
                  {clips.map((clip) => (
                    <ClipCard
                      key={clip.clip_id}
                      clip={clip}
                      jobId={currentJobId}
                      onClipUpdated={handleClipUpdated}
                    />
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-dark-border py-8 text-center text-xs text-gray-500 mt-20">
        <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center space-x-2 text-gray-400">
            <span className="font-bold text-white">IndoClip Pro</span>
            <span>•</span>
            <span>Local 0 Budget OpusClip for Indonesian Content Creators</span>
          </div>
          <p>© 2026 IndoClip Pro. Built with Next.js, FastAPI & FFmpeg.</p>
        </div>
      </footer>
    </div>
  );
}
