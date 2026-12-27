import { Component, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { Feed } from './feed';

@Component({
  selector: 'app-not-found',
  imports: [RouterLink],
  template: `
    <div class="stack">
      <h1>{{ t().notFound }}</h1>
      <a routerLink="/">← {{ t().back }}</a>
    </div>
  `,
})
export class NotFound {
  protected readonly t = inject(LanguageService).t;
}

@Component({
  selector: 'app-status',
  imports: [NotFound],
  template: `
    <div role="status">
      @if (state().error === 'unavailable') {
        <app-not-found />
      } @else if (state().error) {
        <p class="notice problem">{{ state().data ? t().delayed : t().requestFailed }}</p>
      } @else if (!state().data) {
        <p>{{ t().loading }}</p>
      }
    </div>
  `,
  styles: 'p { margin-bottom: 1rem; }',
})
export class Status {
  readonly state = input.required<Feed<unknown>>();
  protected readonly t = inject(LanguageService).t;
}
