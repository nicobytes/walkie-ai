import { ChangeDetectionStrategy, Component, CUSTOM_ELEMENTS_SCHEMA, computed, inject } from '@angular/core';
import { NgtArgs, extend } from 'angular-three';
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { WalkiePanelService } from './walkie-panel.service';
import { STATE_COLORS, WALKIE_MODEL } from './walkie-model';
import { ViewerService } from './viewer.service';

extend(THREE);
extend({ RoundedBoxGeometry });

@Component({
  selector: 'app-walkie-scene',
  standalone: true,
  imports: [NgtArgs],
  schemas: [CUSTOM_ELEMENTS_SCHEMA],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ngt-ambient-light [intensity]="1.15" />
    <ngt-hemisphere-light [skyColor]="'#cfe8d7'" [groundColor]="'#0b100d'" [intensity]="1.1" />
    <ngt-directional-light
      [position]="[7, 11, 9]"
      [intensity]="2.7"
      color="#fff7ed"
      castShadow
      [shadow-mapSize]="[1024, 1024]"
    />
    <ngt-directional-light [position]="[-7, 2, 5]" [intensity]="1.3" color="#7dd3fc" />
    <ngt-point-light [position]="[0, 1, 6]" [intensity]="0.7" color="#ffffff" />
    <ngt-point-light
      [position]="[0, model.ledY + 0.3, model.frontZ + 1.4]"
      [color]="ledColor()"
      [intensity]="0.8"
      [distance]="3.5"
      [decay]="2"
    />

    <ngt-group [rotation]="[viewer.pitch(), viewer.yaw(), 0]">
      <!-- Main shell -->
      <ngt-mesh [position]="[0, 0, 0]" castShadow receiveShadow>
        <ngt-rounded-box-geometry
          *args="[model.bodyW, model.bodyH, model.bodyD, 6, model.cornerR]"
        />
        <ngt-mesh-standard-material [color]="'#232c27'" [roughness]="0.5" [metalness]="0.38" />
      </ngt-mesh>

      <!-- Front faceplate -->
      <ngt-mesh [position]="[0, 0, model.faceZ]" castShadow receiveShadow>
        <ngt-rounded-box-geometry
          *args="[model.faceW, model.faceH, model.faceDepth, 4, 0.42]"
        />
        <ngt-mesh-standard-material [color]="'#303b34'" [roughness]="0.68" [metalness]="0.2" />
      </ngt-mesh>

      <!-- Speaker grille -->
      @for (hole of model.speakerHoles; track $index) {
        <ngt-mesh [position]="hole">
          <ngt-circle-geometry *args="[model.speakerHoleR, 12]" />
          <ngt-mesh-basic-material color="#050806" />
        </ngt-mesh>
      }

      <!-- RGB LED bezel + lens -->
      <ngt-mesh
        [position]="[0, model.ledY, model.surfaceZ]"
        [rotation]="[Math.PI / 2, 0, 0]"
      >
        <ngt-cylinder-geometry *args="[model.ledBezelR, model.ledBezelR, 0.1, 24]" />
        <ngt-mesh-standard-material [color]="'#0b0f0d'" [roughness]="0.5" [metalness]="0.4" />
      </ngt-mesh>
      <ngt-mesh
        [position]="[0, model.ledY, model.surfaceZ + 0.07]"
        [rotation]="[Math.PI / 2, 0, 0]"
      >
        <ngt-cylinder-geometry *args="[model.ledR, model.ledR, 0.1, 24]" />
        <ngt-mesh-standard-material
          [color]="ledColor()"
          [emissive]="ledColor()"
          [emissiveIntensity]="1.1"
          [roughness]="0.25"
        />
      </ngt-mesh>

      <!-- MODEL / LANG / RESET buttons -->
      @for (x of model.buttonXs; track x; let i = $index) {
        <ngt-group [position]="[x, model.buttonY, model.surfaceZ]">
          <ngt-mesh [rotation]="[Math.PI / 2, 0, 0]">
            <ngt-cylinder-geometry *args="[model.buttonR + 0.11, model.buttonR + 0.11, 0.08, 24]" />
            <ngt-mesh-standard-material [color]="'#0b100d'" [roughness]="0.55" [metalness]="0.4" />
          </ngt-mesh>
          <ngt-mesh
            [position]="[0, 0, 0.16]"
            [rotation]="[Math.PI / 2, 0, 0]"
            castShadow
          >
            <ngt-cylinder-geometry *args="[model.buttonR, model.buttonR, model.buttonH, 24]" />
            <ngt-mesh-standard-material
              [color]="buttonColor(i)"
              [roughness]="0.38"
              [metalness]="0.3"
            />
          </ngt-mesh>
        </ngt-group>
      }

      <!-- Microphone port -->
      <ngt-mesh [position]="[0, model.micY, model.surfaceZ]">
        <ngt-circle-geometry *args="[model.micR + 0.05, 18]" />
        <ngt-mesh-basic-material color="#080b09" />
      </ngt-mesh>
      <ngt-mesh [position]="[0, model.micY, model.surfaceZ + 0.005]">
        <ngt-circle-geometry *args="[model.micR, 18]" />
        <ngt-mesh-basic-material color="#000000" />
      </ngt-mesh>

      <!-- Side PTT button -->
      <ngt-mesh [position]="[model.pttX, model.pttY, 0]" castShadow>
        <ngt-rounded-box-geometry
          *args="[model.pttT, model.pttH, model.pttD, 4, 0.2]"
        />
        <ngt-mesh-standard-material
          [color]="pttColor()"
          [emissive]="pttEmissive()"
          [emissiveIntensity]="0.45"
          [roughness]="0.42"
          [metalness]="0.28"
        />
      </ngt-mesh>
      <ngt-mesh [position]="[model.pttX - 0.02, model.pttY, 0]">
        <ngt-rounded-box-geometry *args="[model.pttT * 0.55, model.pttH * 0.55, model.pttD * 0.5, 3, 0.12]" />
        <ngt-mesh-standard-material [color]="'#111714'" [roughness]="0.8" />
      </ngt-mesh>
    </ngt-group>

    <!-- Soft studio floor -->
    <ngt-mesh [position]="[0, -7.15, 0]" [rotation]="[-Math.PI / 2, 0, 0]" receiveShadow>
      <ngt-circle-geometry *args="[9, 64]" />
      <ngt-mesh-standard-material [color]="'#0a0e0c'" [roughness]="1" />
    </ngt-mesh>
  `,
})
export class WalkieScene {
  protected readonly model = WALKIE_MODEL;
  protected readonly viewer = inject(ViewerService);
  private readonly panel = inject(WalkiePanelService);

  protected readonly Math = Math;

  protected readonly ledColor = computed(() => {
    const state = this.panel.state()?.state ?? 'offline';
    return STATE_COLORS[state] ?? STATE_COLORS['offline'];
  });

  protected readonly pttColor = computed(() =>
    this.panel.state()?.state === 'listening' ? '#fbbf24' : '#39443c',
  );

  protected readonly pttEmissive = computed(() =>
    this.panel.state()?.state === 'listening' ? '#fbbf24' : '#000000',
  );

  protected buttonColor(index: number): string {
    if (index === 2) {
      return '#5b2b2b';
    }
    if (index === 1) {
      return '#2c3c4a';
    }
    return '#34423a';
  }
}
