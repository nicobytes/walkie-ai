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
  shellFront: '/models/front-shell.stl',
  shellBack: '/models/back-shell.stl',
  frontPanel: '/models/front-panel.stl',
  speakerRing: '/models/speaker-ring.stl',
  speakerGrille: '/models/speaker-grille.stl',
  ledRing: '/models/led-ring.stl',
  ledLens: '/models/led-lens.stl',
  buttonRed: '/models/button-red.stl',
  buttonGreen: '/models/button-green.stl',
  buttonBlue: '/models/button-blue.stl',
  pttCap: '/models/ptt-cap.stl',
  rotaryKnob: '/models/rotary-knob.stl',
  antennaMast: '/models/antenna-mast.stl',
  antennaCap: '/models/antenna-cap.stl',
  backCover: '/models/back-cover.stl',
} as const;

@Component({
  selector: 'app-walkie-scene',
  standalone: true,
  imports: [NgtArgs],
  schemas: [CUSTOM_ELEMENTS_SCHEMA],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ngt-ambient-light [intensity]="1.25" />
    <ngt-hemisphere-light [skyColor]="'#f4fbff'" [groundColor]="'#7ea9bd'" [intensity]="1.15" />
    <ngt-directional-light
      [position]="[7, 15, 11]"
      [intensity]="2.9"
      color="#fff9ee"
      castShadow
      [shadow-mapSize]="[1024, 1024]"
      [shadow-camera-left]="-10"
      [shadow-camera-right]="10"
      [shadow-camera-top]="14"
      [shadow-camera-bottom]="-9"
    />
    <ngt-directional-light [position]="[-8, 4, 7]" [intensity]="1.5" color="#bfe3ff" />
    <ngt-point-light [position]="[0, 3, 7]" [intensity]="0.8" color="#ffffff" />
    <ngt-point-light
      [position]="[2.1, model.ledY, model.frontZ + 1.2]"
      [color]="ledColor()"
      [intensity]="1.1"
      [distance]="4.5"
      [decay]="2"
    />

    <ngt-group [rotation]="[viewer.pitch(), viewer.yaw(), 0]">
      @let geo = parts.value();
      <ngt-group [scale]="0.1">
        @if (geo) {
          <!-- CadQuery-exported STL meshes (mm) -->
          <ngt-mesh [geometry]="geo['shellFront']" castShadow receiveShadow>
            <ngt-mesh-standard-material
              [color]="'#f2c21a'"
              [roughness]="0.52"
              [metalness]="0.05"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['shellBack']" castShadow receiveShadow>
            <ngt-mesh-standard-material
              [color]="'#e8b612'"
              [roughness]="0.58"
              [metalness]="0.05"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['backCover']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#f2c21a'"
              [roughness]="0.52"
              [metalness]="0.05"
            />
          </ngt-mesh>

          <ngt-mesh [geometry]="geo['frontPanel']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#1c2020'"
              [roughness]="0.86"
              [metalness]="0.05"
            />
          </ngt-mesh>

          <!-- dark backing behind grille and front-panel perforations (mm, inside scaled group) -->
          <ngt-mesh [position]="[-12, 32, 17.2]">
            <ngt-circle-geometry *args="[13.6, 32]" />
            <ngt-mesh-basic-material color="#090b0b" />
          </ngt-mesh>
          <ngt-mesh [position]="[0, -32, 19.6]">
            <ngt-box-geometry *args="[50, 50.5, 0.4]" />
            <ngt-mesh-basic-material color="#101313" />
          </ngt-mesh>

          <ngt-mesh [geometry]="geo['speakerGrille']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#cfd4d7'"
              [roughness]="0.34"
              [metalness]="0.72"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['speakerRing']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#dfe3e5'"
              [roughness]="0.28"
              [metalness]="0.78"
            />
          </ngt-mesh>

          <ngt-mesh [geometry]="geo['ledRing']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#dfe3e5'"
              [roughness]="0.28"
              [metalness]="0.78"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['ledLens']">
            <ngt-mesh-standard-material
              [color]="ledColor()"
              [emissive]="ledColor()"
              [emissiveIntensity]="1.35"
              [roughness]="0.22"
            />
          </ngt-mesh>

          <ngt-mesh [geometry]="geo['buttonRed']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#d9342b'"
              [roughness]="0.4"
              [metalness]="0.1"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['buttonGreen']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#249f68'"
              [roughness]="0.4"
              [metalness]="0.1"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['buttonBlue']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#2e6fb7'"
              [roughness]="0.4"
              [metalness]="0.1"
            />
          </ngt-mesh>

          <ngt-mesh [geometry]="geo['pttCap']" castShadow>
            <ngt-mesh-standard-material
              [color]="pttColor()"
              [emissive]="pttEmissive()"
              [emissiveIntensity]="0.5"
              [roughness]="0.42"
              [metalness]="0.08"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['rotaryKnob']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#f47b20'"
              [roughness]="0.43"
              [metalness]="0.06"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['antennaMast']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#17191a'"
              [roughness]="0.5"
              [metalness]="0.15"
            />
          </ngt-mesh>
          <ngt-mesh [geometry]="geo['antennaCap']" castShadow>
            <ngt-mesh-standard-material
              [color]="'#dc2f2a'"
              [roughness]="0.38"
              [metalness]="0.08"
            />
          </ngt-mesh>

          <!-- Back-cover screws (mm) -->
          @for (pos of model.backScrews; track $index) {
            <ngt-mesh [position]="pos" [rotation]="[Math.PI / 2, 0, 0]">
              <ngt-cylinder-geometry *args="[1.6, 1.6, 0.8, 18]" />
              <ngt-mesh-standard-material
                [color]="'#cfd4d7'"
                [roughness]="0.3"
                [metalness]="0.8"
              />
            </ngt-mesh>
          }
          <!-- Speaker plate screws (front, mm) -->
          @for (pos of model.frontScrews; track $index) {
            <ngt-mesh [position]="pos" [rotation]="[Math.PI / 2, 0, 0]">
              <ngt-cylinder-geometry *args="[1.5, 1.5, 0.8, 18]" />
              <ngt-mesh-standard-material
                [color]="'#cfd4d7'"
                [roughness]="0.3"
                [metalness]="0.8"
              />
            </ngt-mesh>
          }
        }
      </ngt-group>
    </ngt-group>

    <!-- Soft contact shadow on the transparent stage -->
    <ngt-mesh [position]="[0, model.floorY, 0]" [rotation]="[-Math.PI / 2, 0, 0]" receiveShadow>
      <ngt-circle-geometry *args="[9.5, 64]" />
      <ngt-shadow-material [opacity]="0.32" />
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
    this.panel.state()?.state === 'listening' ? '#ffb52e' : '#f47b20',
  );

  protected readonly pttEmissive = computed(() =>
    this.panel.state()?.state === 'listening' ? '#f47b20' : '#000000',
  );
}
