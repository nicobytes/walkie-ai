export interface WalkieState {
  version: string;
  state: 'idle' | 'listening' | 'thinking' | 'speaking' | 'swapping' | 'error';
  model: string;
  runtime: string;
  llm: string;
  language: string;
  persona: string;
  persona_hash: string;
  last_transcript: string;
  last_reply: string;
  history_messages: number;
}

export type InputKind = 'ptt_press' | 'ptt_release' | 'model' | 'lang' | 'reset';
