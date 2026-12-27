import { Component, inject, input, OnInit } from '@angular/core';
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
export class Settings implements OnInit {
  readonly game = input.required<OwnerGame>();
  protected readonly store = inject(DashboardStore);
  protected readonly t = inject(LanguageService).t;
  protected readonly unitIds = Object.keys(units) as Unit[];
  protected title = '';
  protected unit: Unit = 'points';
  protected direction: Direction = 'higher';
  protected editing = false;
  protected achievement: Achievement = { identifier: '', name: '', description: '' };

  // The dashboard mounts a new form when the selected game changes.
  // Responses to key and achievement requests must not erase unsaved edits.
  ngOnInit(): void {
    this.loadSettings(this.game());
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

  protected edit(form: NgForm, badge?: Achievement): void {
    this.store.notice.set(null);
    this.editing = !!badge;
    this.achievement = badge ? { ...badge } : { identifier: '', name: '', description: '' };
    form.resetForm(this.achievement);
  }

  protected saveAchievement(form: NgForm): void {
    if (form.invalid) {
      form.control.markAllAsTouched();
      return;
    }
    const badge = this.achievement;
    this.store.change(
      'achievements',
      {
        identifier: badge.identifier,
        name: badge.name.trim(),
        description: badge.description.trim(),
        create: !this.editing,
      },
      () => this.edit(form),
    );
  }
}
