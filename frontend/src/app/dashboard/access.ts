import { Component, computed, DestroyRef, inject, input } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { LanguageService } from '../language';
import { Environment, KeyAction, OwnerGame } from '../models';
import { DashboardStore } from './store';
import { Notice } from './notice';
import { ActionDialog, DialogData, DialogResult } from './dialog';
import { Integration } from './integration';

@Component({
  selector: 'app-access',
  imports: [Notice, Integration],
  templateUrl: './access.html',
  styles: `
    .key {
      display: grid;
      gap: 0.35rem;
      padding-block: 0.7rem;
    }
    .key:first-child {
      padding-top: 0;
    }
    .key:last-child {
      padding-bottom: 0;
    }
    .key .row {
      gap: 0.35rem 0.5rem;
    }
    .key-heading {
      flex-wrap: nowrap;
    }
    .key-heading h3 {
      flex-shrink: 0;
    }
  `,
})
export class Access {
  readonly game = input.required<OwnerGame>();
  protected readonly t = inject(LanguageService).t;
  protected readonly store = inject(DashboardStore);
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
    action: KeyAction,
    primary: HTMLButtonElement,
  ): void {
    if (this.store.busy()) return;
    const t = this.t();
    const update = () =>
      this.store.key(environment, action, (key) =>
        this.open({
          kind: 'key',
          game: this.gameLabel(),
          environment,
          key,
          title: t.newKey,
          details: t.keyWarning,
        }),
      );
    if (action === 'create') {
      update();
      return;
    }
    const label = action === 'rotate' ? t.rotate : t.revoke;
    this.open(
      {
        kind: 'confirm',
        game: this.gameLabel(),
        environment,
        title: label,
        details: t.invalidate,
        confirm: label,
      },
      (result) => {
        if (result !== true) return;
        // The revoke button disappears on success. Its neighbour remains in the tab order.
        if (action === 'revoke') primary.focus();
        update();
      },
    );
  }

  protected reset(): void {
    // Keep focus on the trigger when the dialog closes while the request runs.
    if (this.store.busy()) return;
    const t = this.t();
    this.open(
      {
        kind: 'reset',
        game: this.gameLabel(),
        title: t.devReset,
        confirm: t.reset,
      },
      (scope) => {
        if (scope === 'highscore' || scope === 'full') {
          this.store.change('reset', { environment: 'development', scope });
        }
      },
    );
  }

  private open(data: DialogData, onClose?: (result?: DialogResult) => void): void {
    const reveal = data.kind === 'key';
    const ref = this.dialog.open<ActionDialog, DialogData, DialogResult>(ActionDialog, {
      data,
      disableClose: reveal,
      closeOnNavigation: !reveal,
      ariaLabelledBy: 'action-title',
      ariaDescribedBy: data.kind === 'reset' ? 'action-target' : 'action-target action-note',
      width: '28rem',
      maxWidth: 'calc(100vw - 2rem)',
      enterAnimationDuration: 0,
      exitAnimationDuration: 0,
    });
    if (reveal) this.store.keyVisible.set(true);
    const unregister = this.destroyRef.onDestroy(() => ref.close());
    ref
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((result) => {
        unregister();
        if (reveal) this.store.keyVisible.set(false);
        onClose?.(result);
      });
  }
}
