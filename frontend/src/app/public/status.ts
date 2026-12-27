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
      @if (state().data) {
        @if (state().error) {
          <strong class="small">{{ t().delayed }}</strong>
        } @else {
          <span class="live">{{ t().live }}</span>
        }
      } @else if (state().error === 'unavailable') {
        <app-not-found />
      } @else {
        <p>{{ state().error ? t().requestFailed : t().loading }}</p>
      }
    </div>
  `,
  styles: `
    strong {
      color: var(--red);
    }
    .live {
      color: var(--green);
      display: inline-flex;
      gap: 0.4rem;
      align-items: center;
      font-size: 0.875rem;
      font-weight: 700;
    }
    .live::before {
      content: '';
      width: 0.5rem;
      height: 0.5rem;
      border-radius: 50%;
      background: #09875e;
    }
  `,
})
export class Status {
  readonly state = input.required<Feed<unknown>>();
  protected readonly t = inject(LanguageService).t;
}
