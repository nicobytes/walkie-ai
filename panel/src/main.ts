import { bootstrapApplication } from '@angular/platform-browser';
import { provideNgtRenderer } from 'angular-three/dom';
import { App } from './app/app';

bootstrapApplication(App, {
  providers: [provideNgtRenderer()],
}).catch((err) => console.error(err));
