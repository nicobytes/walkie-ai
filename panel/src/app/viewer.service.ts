import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ViewerService {
  readonly yaw = signal(0.45);
  readonly pitch = signal(0.07);
  readonly dragging = signal(false);

  private lastX = 0;
  private lastY = 0;

  startDrag(event: PointerEvent): void {
    this.dragging.set(true);
    this.lastX = event.clientX;
    this.lastY = event.clientY;
    const target = event.currentTarget;
    if (target instanceof HTMLElement) {
      target.setPointerCapture?.(event.pointerId);
    }
  }

  drag(event: PointerEvent): void {
    if (!this.dragging()) {
      return;
    }
    const dx = event.clientX - this.lastX;
    const dy = event.clientY - this.lastY;
    this.lastX = event.clientX;
    this.lastY = event.clientY;
    this.yaw.update((value) => value + dx * 0.008);
    this.pitch.update((value) => Math.max(-0.55, Math.min(0.55, value + dy * 0.006)));
  }

  endDrag(event?: PointerEvent): void {
    if (event) {
      event.preventDefault();
    }
    this.dragging.set(false);
  }

  resetView(): void {
    this.yaw.set(0.45);
    this.pitch.set(0.07);
  }
}
