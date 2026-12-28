import { Routes } from '@angular/router';
import { Home } from './public/home';
import { JamView } from './public/jam';
import { GameView } from './public/game';
import { PlayerView } from './public/player';
import { NotFound } from './public/status';

const dashboard = () => import('./dashboard/dashboard').then((m) => m.DashboardRoute);

export const routes: Routes = [
  { path: '', component: Home },
  { path: 'jams/:jam', component: JamView },
  { path: 'games/:game', component: GameView },
  { path: 'jams/:jam/players/:name', component: PlayerView },
  { path: 'dashboard', loadComponent: dashboard },
  { path: 'dashboard/jams/:jam', loadComponent: dashboard },
  {
    path: 'docs/api',
    loadComponent: () => import('./reference/api-reference').then((m) => m.ApiReference),
  },
  { path: '**', component: NotFound },
];
