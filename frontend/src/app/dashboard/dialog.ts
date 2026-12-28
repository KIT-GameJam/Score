import { Component, HostListener, inject, signal } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { Environment } from '../models';
import { LanguageService } from '../language';

export interface DialogData {
  game: string;
  environment: Environment;
  title: string;
  details: string;
  confirm?: string;
  key?: string;
}

@Component({
  imports: [MatDialogModule],
  template: `
    <div class="stack pad">
      <h2 id="action-title">{{ data.title }}</h2>
      <strong id="action-target">{{ data.game }} · {{ t()[data.environment] }}</strong>
      <p id="action-note">{{ data.details }}</p>
      @if (data.key; as key) {
        <code>{{ key }}</code>
        @if (result() === 'failed') {
          <p role="status">{{ t().manual }}</p>
        }
        <div class="row">
          <button type="button" class="button primary" (click)="copy(key)">
            {{ result() === 'copied' ? t().copied : t().copy }}
          </button>
          <button type="button" class="button" mat-dialog-close>{{ t().close }}</button>
        </div>
      } @else {
        <div class="row">
          <button type="button" class="button" mat-dialog-close>{{ t().cancel }}</button>
          <button type="button" class="button primary" [mat-dialog-close]="true">
            {{ data.confirm }}
          </button>
        </div>
      }
    </div>
  `,
  styles: 'code {background:var(--wash);padding:.8rem;user-select:all;overflow-wrap:anywhere;}',
})
export class ActionDialog {
  protected readonly data = inject<DialogData>(MAT_DIALOG_DATA);
  protected readonly t = inject(LanguageService).t;
  protected readonly result = signal<'idle' | 'copied' | 'failed'>('idle');
  private readonly ref = inject(MatDialogRef);

  @HostListener('window:pagehide')
  close(): void {
    this.ref.close();
  }

  protected async copy(key: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(key);
      this.result.set('copied');
    } catch {
      this.result.set('failed');
    }
  }
}
