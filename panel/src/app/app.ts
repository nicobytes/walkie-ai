import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { NgtCanvas } from 'angular-three/dom';
import { InputKind } from './app.models';
import { ViewerService } from './viewer.service';
import { WalkiePanelService } from './walkie-panel.service';
import { WalkieScene } from './walkie-scene';

@Component({
  selector: 'app-root',
  imports: [NgtCanvas, WalkieScene],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  protected readonly panel = inject(WalkiePanelService);
  protected readonly viewer = inject(ViewerService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly pttActive = signal(false);

  ngOnInit(): void {
    this.panel.connect();
    this.destroyRef.onDestroy(() => {
      this.panel.disconnect();
    });
  }

  protected stateClass(): string {
    return this.panel.state()?.state ?? 'offline';
  }

  protected stateLabel(): string {
    const state = this.panel.state()?.state;
    switch (state) {
      case 'idle':
        return 'en espera';
      case 'listening':
        return 'escuchando';
      case 'thinking':
        return 'pensando';
      case 'speaking':
        return 'hablando';
      case 'swapping':
        return 'cambiando de modelo';
      case 'error':
        return 'algo falló';
      default:
        return 'sin conexión';
    }
  }

  protected languageCode(): string {
    return (this.panel.state()?.language ?? 'es').toUpperCase();
  }

  protected languageName(): string {
    const code = this.panel.state()?.language;
    if (code === 'es') {
      return 'Español';
    }
    if (code === 'en') {
      return 'English';
    }
    return '—';
  }

  protected shortHash(): string {
    return this.panel.state()?.persona_hash.slice(0, 8) ?? '—';
  }

  protected send(kind: InputKind): void {
    void this.panel.send(kind);
  }

  protected pttDown(event: Event): void {
    event.preventDefault();
    if (this.pttActive()) {
      return;
    }
    if (event instanceof PointerEvent) {
      const target = event.currentTarget;
      if (target instanceof HTMLElement) {
        target.setPointerCapture?.(event.pointerId);
      }
    }
    this.pttActive.set(true);
    this.send('ptt_press');
  }

  protected pttUp(event?: Event): void {
    event?.preventDefault();
    if (!this.pttActive()) {
      return;
    }
    this.pttActive.set(false);
    this.send('ptt_release');
  }
}
