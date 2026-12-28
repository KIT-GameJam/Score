import { Component, computed, inject, viewChild } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormsModule, NgForm } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { pageTitle } from '../public/feed';
import { NotFound } from '../public/status';
import { DashboardStore } from './store';
import { Settings } from './settings';
import { Access } from './access';
import { Notice } from './notice';

@Component({
  selector: 'app-dashboard',
  imports: [RouterLink, FormsModule, Settings, Access, Notice, NotFound],
  providers: [DashboardStore],
  templateUrl: './dashboard.html',
  styles: `
    .register {
      max-width: 32rem;
      gap: 1.15rem;
    }
    .page-header:has(.game-links) {
      padding-bottom: 1rem;
      border-bottom: 1px solid var(--rule);
    }
    .session,
    .game-links {
      font-size: 0.94rem;
    }
    .session {
      margin-left: auto;
    }
    .columns {
      grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr);
    }
    .choices {
      max-width: 42rem;
    }
    .choices .row {
      padding-block: 0.8rem;
    }
    .choices a {
      font-weight: 600;
      text-decoration: none;
    }
    .choices a span:first-child {
      text-decoration: underline;
      text-underline-offset: 0.18em;
    }
    .choices a:hover {
      background: var(--wash);
    }
    @media (max-width: 48rem) {
      .columns {
        grid-template-columns: minmax(0, 1fr);
      }
    }
  `,
})
export class Dashboard {
  protected readonly store = inject(DashboardStore);
  protected readonly t = inject(LanguageService).t;
  protected readonly loginError = inject(ActivatedRoute).snapshot.queryParamMap.get('error');
  protected readonly loginUrl = computed(() => {
    const jam = this.store.jam();
    return jam ? '/auth/login?jam=' + jam.id : '/auth/login';
  });
  protected readonly heading = computed(() => {
    const jam = this.store.jam();
    if (this.store.unavailable()) return this.t().notFound;
    const game = this.store.current();
    if (game) return game.title;
    if (jam) return this.t().registerFor(jam.name);
    if (this.store.session()?.user && !this.store.owned().length) return this.t().chooseJam;
    return this.t().owner;
  });

  constructor() {
    pageTitle(() => (this.store.session() ? this.heading() : this.t().dashboard));
    this.store.load();
  }

  protected register(form: NgForm, title: string): void {
    if (form.invalid) {
      form.control.markAllAsTouched();
      return;
    }
    this.store.register(title.trim());
  }
}

// A different jam starts a fresh form, cancels pending reads and closes key dialogs,
// including when Angular reuses the route for browser Back or Forward.
@Component({
  imports: [Dashboard],
  host: { '(window:beforeunload)': 'warnOnUnload($event)' },
  template: `
    @for (id of [params().get('jam')]; track id) {
      <app-dashboard />
    }
  `,
})
export class DashboardRoute {
  protected readonly params = toSignal(inject(ActivatedRoute).paramMap, { requireSync: true });
  private readonly store = viewChild(DashboardStore);

  // The server can finish a write even if navigation discards the response,
  // including the only copy of a newly issued game key.
  canLeave(): boolean {
    return !this.store()?.saving();
  }

  protected warnOnUnload(event: BeforeUnloadEvent): void {
    if (!this.canLeave()) event.preventDefault();
  }
}
