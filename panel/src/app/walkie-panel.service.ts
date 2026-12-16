import { Injectable, signal } from '@angular/core';
import { InputKind, WalkieState } from './app.models';

@Injectable({ providedIn: 'root' })
export class WalkiePanelService {
  readonly state = signal<WalkieState | null>(null);
  readonly connected = signal(false);
  readonly error = signal<string | null>(null);

  private source: EventSource | null = null;

  connect(): void {
    if (this.source !== null) {
      return;
    }
    void this.refresh();
    this.source = new EventSource('/api/events');
    this.source.onopen = () => {
      this.connected.set(true);
      this.error.set(null);
    };
    this.source.onmessage = (event: MessageEvent<string>) => {
      this.connected.set(true);
      this.error.set(null);
      this.state.set(JSON.parse(event.data) as WalkieState);
    };
    this.source.onerror = () => {
      this.connected.set(false);
    };
  }

  disconnect(): void {
    this.source?.close();
    this.source = null;
    this.connected.set(false);
  }

  async refresh(): Promise<void> {
    try {
      const response = await fetch('/api/state');
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      this.state.set((await response.json()) as WalkieState);
    } catch (err) {
      this.error.set(err instanceof Error ? err.message : 'state unavailable');
    }
  }

  async send(kind: InputKind): Promise<void> {
    try {
      const response = await fetch('/api/input', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kind }),
      });
      if (!response.ok) {
        const detail = await response.text();
        throw new Error(detail || `HTTP ${response.status}`);
      }
      this.error.set(null);
      void this.refresh();
    } catch (err) {
      this.error.set(err instanceof Error ? err.message : 'input failed');
    }
  }
}
