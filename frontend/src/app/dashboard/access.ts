import { Component, computed, DestroyRef, inject, input, signal } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { LanguageService } from '../language';
import { Environment, OwnerGame } from '../models';
import { DashboardStore } from './store';
import { Notice } from './notice';
import { ActionDialog, DialogData } from './dialog';

@Component({
  selector: 'app-access',
  imports: [Notice],
  templateUrl: './access.html',
  styles: `
    .key {
      padding-block: 0.7rem;
    }
    .key:first-child {
      padding-top: 0;
    }
    .key:last-child {
      padding-bottom: 0;
    }
    .key .row {
      gap: 0.6rem;
    }
    summary {
      cursor: pointer;
      font-weight: 600;
    }
    details[open] summary {
      margin-bottom: 0.85rem;
    }
    .scope {
      display: flex;
      align-items: start;
      gap: 0.6rem;
      font-size: 0.94rem;
      font-weight: 400;
      cursor: pointer;
    }
    .scope input {
      width: 1rem;
      height: 1rem;
      flex: none;
      margin: 0.2rem 0 0;
      accent-color: var(--red);
    }
  `,
})
export class Access {
  readonly game = input.required<OwnerGame>();
  readonly apiBaseUrl = input.required<string>();
  protected readonly t = inject(LanguageService).t;
  protected readonly store = inject(DashboardStore);
  protected readonly target = signal('godot-gdscript');
  protected readonly scope = signal<'full' | 'highscore'>('highscore');
  private readonly gameLabel = computed(() => this.game().title + ' · ' + this.game().jam.name);
  private readonly dialog = inject(MatDialog);
  private readonly destroyRef = inject(DestroyRef);
  protected readonly keys = computed(() =>
    (['development', 'production'] as const).map((environment) => {
      const key = this.game().keys.find((item) => item.environment === environment);
      return { environment, prefix: key?.active ? key.prefix : null };
    }),
  );

  protected manageKey(
    environment: Environment,
    action: 'rotate' | 'revoke',
    active: boolean,
  ): void {
    const t = this.t();
    const update = () =>
      this.store.key(environment, action, (key) =>
        this.open({
          game: this.gameLabel(),
          environment,
          key,
          title: t.newKey,
          details: t.keyWarning,
        }),
      );
    if (!active) {
      update();
      return;
    }
    const label = action === 'rotate' ? t.rotate : t.revoke;
    this.open(
      {
        game: this.gameLabel(),
        environment,
        title: label,
        details: t.invalidate,
        confirm: label,
      },
      update,
    );
  }

  protected reset(scope: 'full' | 'highscore'): void {
    const t = this.t();
    this.open(
      {
        game: this.gameLabel(),
        environment: 'development',
        title: scope === 'full' ? t.full : t.highscoreOnly,
        details: scope === 'full' ? t.clearFull : t.clearBoard,
        confirm: t.reset,
      },
      () => this.store.change('reset', { environment: 'development', scope }),
    );
  }

  private open(data: DialogData, confirmed?: () => void): void {
    const ref = this.dialog.open<ActionDialog, DialogData, boolean>(ActionDialog, {
      data,
      ariaLabelledBy: 'action-title',
      ariaDescribedBy: 'action-note',
      width: '28rem',
      maxWidth: 'calc(100vw - 2rem)',
      enterAnimationDuration: 0,
      exitAnimationDuration: 0,
    });
    const unregister = this.destroyRef.onDestroy(() => ref.close());
    ref
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((ok) => {
        unregister();
        if (ok === true) confirmed?.();
      });
  }
}
