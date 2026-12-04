export interface WordTiming {
  word: string;
  start: number;
  end: number;
  probability?: number;
}

export interface ViralityBreakdown {
  hook_score: number;
  flow_score: number;
  engagement_score: number;
}

export type LayoutMode = 'AUTO' | 'PODCAST' | 'GAMING' | 'SOLO';
export type AspectRatio = '9:16' | '16:9';
export type SubtitleColor = 'OPUS_GREEN' | 'SALMON_PINK' | 'CYBER_YELLOW';
export type SubtitleStyle = 'hormozi' | 'minimal' | 'none';

export interface ClipResultItem {
  clip_id: string;
  index: number;
  title: string;
  hook_banner: string;
  virality_score: number;
  score_breakdown: ViralityBreakdown;
  category: 'PODCAST' | 'GAMING' | 'SOLO' | string;
  start_time: number;
  end_time: number;
  duration: number;
  teaser_hook_start?: number | null;
  teaser_hook_end?: number | null;
  teaser_duration?: number;
  orig_start_time?: number;
  orig_end_time?: number;
  subtitle_style?: SubtitleStyle | string;
  subtitle_color?: SubtitleColor | string;
  aspect_ratio?: AspectRatio | string;
  corrected_words: WordTiming[];
  social_caption: string;
  video_url: string;
  thumbnail_url?: string;
  reframed_video_path?: string;
  composed_video_path?: string | null;
  peaks_in_clip?: number[];
}

export interface JobState {
  job_id: string;
  status: 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
  current_stage: string;
  progress: number;
  message: string;
  youtube_url: string;
  topic_focus?: string | null;
  layout_mode?: LayoutMode | string;
  aspect_ratio?: AspectRatio | string;
  subtitle_color?: SubtitleColor | string;
  subtitle_style?: SubtitleStyle | string;
  video_title?: string;
  duration?: number;
  clips: ClipResultItem[];
  audio_peaks_count?: number;
  error?: string;
}

export interface PipelineProgressEvent {
  job_id: string;
  stage: string;
  stage_number: number;
  progress: number;
  message: string;
  data?: any;
}

export interface HistoryProjectItem {
  job_id: string;
  video_title: string;
  youtube_url: string;
  topic_focus?: string | null;
  aspect_ratio?: AspectRatio | string;
  subtitle_style?: SubtitleStyle | string;
  created_at: string;
  updated_at: string;
  clips: ClipResultItem[];
}
