export type Source = {
  chunk_id: string;
  video_id: string;
  title: string;
  text: string;
  start: number;
  end: number;
  part: number;
  part_count: number;
  upload_date: string | null;
  duration: number | null;
  view_count: number | null;
  thumbnail: string | null;
  url: string;
  shorts_url: string | null;
  score: number;
};

export type CorpusVideo = {
  video_id: string;
  title: string;
  upload_date: string | null;
  duration: number | null;
  view_count: number | null;
  shorts_url: string | null;
};

/** /api/ask akışındaki satırlar (NDJSON). */
export type StreamEvent =
  | { type: "sources"; sources: Source[] }
  | { type: "delta"; text: string }
  | { type: "done" }
  | { type: "error"; message: string };
