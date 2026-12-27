import { Component, inject } from '@angular/core';
import { FormsModule, NgForm } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { pageTitle } from '../public/feed';
import { DashboardStore } from './store';
import { Settings } from './settings';
import { Access } from './access';
import { Notice } from './notice';

@Component({
  imports: [RouterLink, FormsModule, Settings, Access, Notice],
  providers: [DashboardStore],
  templateUrl: './dashboard.html',
  styles: `
    .register {
      max-width: 32rem;
      gap: 1.15rem;
    }
    .register .button {
      justify-self: start;
    }
    .chooser {
      border-bottom: 1px solid var(--rule);
      padding-block: 0.6rem 1.2rem;
    }
    .choice {
      grid-template-columns: auto minmax(0, 22rem);
      align-items: center;
      gap: 0.4rem 1rem;
      max-width: 100%;
    }
    .session,
    .chooser a {
      font-size: 0.94rem;
    }
    .columns {
      grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr);
    }
    @media (max-width: 48rem) {
      .columns,
      .choice {
        grid-template-columns: minmax(0, 1fr);
      }
      .choice {
        width: 100%;
      }
    }
  `,
})
export class Dashboard {
  protected readonly store = inject(DashboardStore);
  protected readonly t = inject(LanguageService).t;
  protected readonly loginError = inject(ActivatedRoute).snapshot.queryParamMap.get('error');
  protected jamId: number | null = null;
  protected title = '';

  constructor() {
    pageTitle(() => this.t().dashboard);
    this.store.load();
  }

  protected select(id: number | null): void {
    this.jamId = null;
    this.title = '';
    this.store.select(id);
  }

  protected register(form: NgForm): void {
    if (form.invalid || !this.jamId) {
      form.control.markAllAsTouched();
      return;
    }
    this.store.register(this.jamId, this.title.trim());
  }
}
