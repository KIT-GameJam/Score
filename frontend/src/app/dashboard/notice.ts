import { Component, inject, input } from '@angular/core';
import { LanguageService } from '../language';
import { DashboardStore } from './store';

@Component({
  selector: 'app-notice',
  template: `
    @if (store.notice(); as note) {
      @if (note.section === section()) {
        @if (note.error) {
          <p role="alert" class="notice problem">{{ t().errors[note.error] }}</p>
        } @else if (note.message) {
          <p role="status" class="notice">{{ t()[note.message] }}</p>
        }
      }
    }
  `,
  styles: ':host:empty{ display:none; }',
})
export class Notice {
  readonly section = input.required<string>();
  protected readonly store = inject(DashboardStore);
  protected readonly t = inject(LanguageService).t;
}
