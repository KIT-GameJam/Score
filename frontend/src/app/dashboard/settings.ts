import {
  afterNextRender,
  Component,
  computed,
  ElementRef,
  inject,
  Injector,
  input,
  OnChanges,
  SimpleChanges,
  viewChild,
} from '@angular/core';
import { FormsModule, NgForm } from '@angular/forms';
import { LanguageService } from '../language';
import { Achievement, Direction, OwnerGame, Unit, units } from '../models';
import { Notice } from './notice';
import { DashboardStore } from './store';

@Component({
  selector: 'app-settings',
  imports: [FormsModule, Notice],
  templateUrl: './settings.html',
  styles: `
    summary {
      cursor: pointer;
      width: fit-content;
    }
    details p {
      margin-top: 0.4rem;
    }
    #achievement-editor form {
      padding-block: 1.25rem;
      border-bottom: 1px solid var(--rule);
    }
    app-notice:not(:empty) {
      display: block;
      margin-top: 0.75rem;
    }
    code {
      color: var(--muted);
    }
    .detail .row {
      gap: 0.2rem 0.7rem;
      margin-bottom: 0.2rem;
    }
    .pair {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1rem;
    }
    .list > li {
      padding: 0.8rem 0;
    }
    .detail {
      flex: 1;
      min-width: 8rem;
    }
    @media (max-width: 34rem) {
      .pair {
        grid-template-columns: minmax(0, 1fr);
      }
    }
  `,
})
export class Settings implements OnChanges {
  readonly game = input.required<OwnerGame>();
  protected readonly store = inject(DashboardStore);
  protected readonly t = inject(LanguageService).t;
  protected readonly unitIds = Object.keys(units) as Unit[];
  protected readonly atLimit = computed(
    () => this.game().achievement_count >= this.game().achievement_limit,
  );
  protected title = '';
  protected unit: Unit = 'points';
  protected direction: Direction = 'higher';
  protected editor: {
    data: Achievement;
    origin: HTMLButtonElement;
    original?: Achievement;
  } | null = null;
  private readonly injector = inject(Injector);
  private readonly identifierInput = viewChild<ElementRef<HTMLInputElement>>('identifierInput');
  private readonly nameInput = viewChild<ElementRef<HTMLInputElement>>('nameInput');

  // The dashboard mounts a new form when the selected game changes.
  // Responses to key and achievement requests must not erase unsaved edits.
  ngOnChanges(changes: SimpleChanges): void {
    const game = this.game();
    if (changes['game']?.firstChange) this.loadSettings(game);
    else if (game.board_locked) {
      // Another player may have posted the first score while this form was open.
      this.unit = game.unit;
      this.direction = game.direction;
    }
  }

  hasEdits(): boolean {
    const game = this.game();
    return (
      this.title !== game.title ||
      this.unit !== game.unit ||
      this.direction !== game.direction ||
      this.achievementChanged()
    );
  }

  private achievementChanged(): boolean {
    if (!this.editor) return false;
    const { data, original } = this.editor;
    return (
      data.identifier !== (original?.identifier ?? '') ||
      data.name !== (original?.name ?? '') ||
      data.description !== (original?.description ?? '')
    );
  }

  private loadSettings(game: OwnerGame): void {
    this.title = game.title;
    this.unit = game.unit;
    this.direction = game.direction;
  }

  protected changeUnit(unit: Unit): void {
    this.direction = units[unit];
  }

  protected save(form: NgForm): void {
    if (this.store.busy()) return;
    if (form.invalid) {
      form.control.markAllAsTouched();
      return;
    }
    const game = this.game();
    this.store.change(
      'settings',
      {
        title: this.title.trim(),
        unit: game.board_locked ? game.unit : this.unit,
        direction: game.board_locked ? game.direction : this.direction,
      },
      // The input still contains the previous game until the next render.
      (saved) => this.loadSettings(saved),
    );
  }

  protected edit(origin: HTMLButtonElement, badge?: Achievement): void {
    if (this.store.busy() || this.editor || (!badge && this.atLimit())) return;
    this.store.notice.set(null);
    this.editor = {
      data: badge ? { ...badge } : { identifier: '', name: '', description: '' },
      origin,
      original: badge,
    };
    afterNextRender(
      () => {
        const field = badge ? this.nameInput() : this.identifierInput();
        field?.nativeElement.focus();
      },
      { injector: this.injector },
    );
  }

  protected cancelEditor(): void {
    if (this.store.busy()) return;
    if (!this.achievementChanged() || window.confirm(this.t().discard)) this.closeEditor();
  }

  private closeEditor(): void {
    const origin = this.editor?.origin;
    this.editor = null;
    this.store.notice.set(null);
    afterNextRender(() => origin?.focus(), { injector: this.injector });
  }

  protected saveAchievement(form: NgForm): void {
    if (this.store.busy() || !this.editor || (!this.editor.original && this.atLimit())) return;
    if (form.invalid) {
      form.control.markAllAsTouched();
      return;
    }
    const badge = this.editor.data;
    this.store.change(
      'achievements',
      {
        identifier: badge.identifier,
        name: badge.name.trim(),
        description: badge.description.trim(),
        create: !this.editor.original,
      },
      () => this.closeEditor(),
    );
  }
}
