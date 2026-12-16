import {
  ChangeDetectionStrategy,
  Component,
  CUSTOM_ELEMENTS_SCHEMA,
  computed,
  inject,
} from '@angular/core';
import { NgtArgs, extend, loaderResource } from 'angular-three';
import * as THREE from 'three';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { STATE_COLORS, WALKIE_MODEL } from './walkie-model';
import { ViewerService } from './viewer.service';
import { WalkiePanelService } from './walkie-panel.service';

extend(THREE);

const MODEL_PARTS = {
  shellFront: '/models/shell-front.stl',
  shellBack: '/models/shell-back.stl',
  button1: '/models/button-1.stl',
  button2: '/models/button-2.stl',
  button3: '/models/button-3.stl',
  pttCap: '/models/ptt-cap.stl',
  ledLens: '/models/led-lens.stl',
} as const;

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
      @let geo = parts.value();
      <ngt-group [scale]="0.1">
        @if (geo) {
          <!-- CadQuery-exported STL meshes (mm) -->
          <ngt-mesh [geometry]="geo['shellFront']" castShadow receiveShadow>
            <ngt-mesh-standard-material [color]="'#232c27'" [roughness]="0.5" [metalness]="0.38" />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['shellBack']" castShadow receiveShadow>
            <ngt-mesh-standard-material [color]="'#1d2520'" [roughness]="0.58" [metalness]="0.34" />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['button1']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#34423a'"
              [roughness]="0.38"
              [metalness]="0.3"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['button2']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#2c3c4a'"
              [roughness]="0.38"
              [metalness]="0.3"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['button3']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#5b2b2b'"
              [roughness]="0.38"
              [metalness]="0.3"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['pttCap']" castShadow>
            <ngt-mesh-standard-material
              [color]="pttColor()"
              [emissive]="pttEmissive()"
              [emissiveIntensity]="0.45"
              [roughness]="0.42"
              [metalness]="0.28"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['ledLens']">
            <ngt-mesh-standard-material
              [color]="ledColor()"
              [emissive]="ledColor()"
              [emissiveIntensity]="1.1"
              [roughness]="0.25"
            />
          </ngt-mesh>
        }
      </ngt-group>
    </ngt-group>

    <!-- Soft studio floor -->
    <ngt-mesh [position]="[0, -7.4, 0]" [rotation]="[-Math.PI / 2, 0, 0]" receiveShadow>
      <ngt-circle-geometry *args="[10, 64]" />
      <ngt-mesh-standard-material [color]="'#0a0e0c'" [roughness]="1" />
    </ngt-mesh>
  `,
})
export class WalkieScene {
  protected readonly model = WALKIE_MODEL;
  protected readonly viewer = inject(ViewerService);
  private readonly panel = inject(WalkiePanelService);
  protected readonly Math = Math;

  protected readonly parts = loaderResource(() => STLLoader, () => MODEL_PARTS);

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
}
