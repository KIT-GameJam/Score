import { Component, HostListener, inject, signal } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { Environment, ResetScope } from '../models';
import { LanguageService } from '../language';

export type DialogResult = true | ResetScope;

export type DialogData = {
  game: string;
  environment: Environment;
  title: string;
  details: string;
} & (
  | { kind: 'key'; key: string }
  | { kind: 'confirm'; confirm: string }
  | { kind: 'reset'; environment: 'development'; confirm: string }
);

@Component({
  imports: [MatDialogModule],
  template: `
    <div class="stack pad">
      <h2 id="action-title">{{ data.title }}</h2>
      <strong id="action-target">{{ data.game }} · {{ t()[data.environment] }}</strong>
      <p id="action-note">{{ data.details }}</p>
      @if (data.kind === 'key') {
        <code>{{ data.key }}</code>
        @if (result() === 'failed') {
          <p role="status">{{ t().manual }}</p>
        }
        <div class="row">
          <button type="button" class="button primary" (click)="copy(data.key)">
            {{ result() === 'copied' ? t().copied : t().copy }}
          </button>
          <button type="button" class="button" mat-dialog-close>{{ t().close }}</button>
        </div>
      } @else {
        @if (data.kind === 'reset') {
          <div class="stack" role="radiogroup" aria-labelledby="action-title">
            @for (option of scopes; track option) {
              <label>
                <input
                  type="radio"
                  name="scope"
                  [value]="option"
                  [checked]="scope() === option"
                  (change)="scope.set(option)"
                  [attr.aria-labelledby]="'label-' + option"
                  [attr.aria-describedby]="'help-' + option"
                />
                <span>
                  <span [id]="'label-' + option">{{
                    option === 'full' ? t().full : t().highscoreOnly
                  }}</span>
                  <small [id]="'help-' + option">{{
                    option === 'full' ? t().clearFull : t().clearBoard
                  }}</small>
                </span>
              </label>
            }
          </div>
          <small id="reset-undo">{{ t().resetUndo }}</small>
        }
        <div class="row actions">
          <button type="button" class="button" mat-dialog-close>{{ t().cancel }}</button>
          <button
            type="button"
            class="button primary"
            [mat-dialog-close]="data.kind === 'reset' ? scope() : true"
          >
            {{ data.confirm }}
          </button>
        </div>
      }
    </div>
  `,
  styles: `
    code {
      background: var(--wash);
      padding: 0.8rem;
      user-select: all;
      overflow-wrap: anywhere;
    }
    label {
      display: flex;
      gap: 0.6rem;
      align-items: start;
      cursor: pointer;
    }
    label small {
      display: block;
      margin-top: 0.15rem;
      text-wrap: pretty;
    }
    input {
      width: 1rem;
      height: 1rem;
      flex: none;
      margin: 0.2rem 0 0;
      accent-color: var(--red);
    }
    .actions {
      justify-content: flex-end;
      gap: 0.6rem;
    }
  `,
})
export class ActionDialog {
  protected readonly data = inject<DialogData>(MAT_DIALOG_DATA);
  protected readonly t = inject(LanguageService).t;
  protected readonly result = signal<'idle' | 'copied' | 'failed'>('idle');
  protected readonly scopes = ['highscore', 'full'] as const;
  protected readonly scope = signal<ResetScope>('highscore');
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
