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
      max-width: 34rem;
    }
    .choice {
      max-width: min(100%, 30rem);
    }
    h2 {
      min-width: 0;
    }
    .session {
      font-size: 0.92rem;
    }
    .hero .button {
      justify-self: start;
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
