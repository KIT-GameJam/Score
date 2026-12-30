import { Route, Routes } from '@angular/router';
import type { DashboardRoute } from './dashboard/dashboard';
import { lazyPage } from './lazy-page';
import { Home } from './public/home';
import { JamView } from './public/jam';
import { GameView } from './public/game';
import { PlayerView } from './public/player';
import { NotFound } from './public/status';

const dashboard: Route = {
  loadComponent: () => lazyPage(import('./dashboard/dashboard').then((m) => m.DashboardRoute)),
  // Matrix parameters can override the jam ID in Angular's route parameters.
  canMatch: [(_, segments) => segments.every((s) => Object.keys(s.parameters).length === 0)],
  canDeactivate: [(page: DashboardRoute) => page.canLeave()],
};

export const routes: Routes = [
  { path: '', component: Home },
  { path: 'jams/:jam', component: JamView },
  { path: 'games/:game', component: GameView },
  { path: 'jams/:jam/players/:name', component: PlayerView },
  { path: 'dashboard', ...dashboard },
  { path: 'dashboard/jams/:jam', ...dashboard },
  {
    path: 'docs/api',
    loadComponent: () => lazyPage(import('./reference/api-reference').then((m) => m.ApiReference)),
  },
  { path: '**', component: NotFound },
];
