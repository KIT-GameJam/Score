import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { GamePage } from '../models';
import { Board } from './board';
import { live, pageTitle, validId } from './feed';
import { Status } from './status';

@Component({
  imports: [Board, RouterLink, Status],
  template: `
    @if (feed().data; as game) {
      <div class="page-header">
        <a class="back" [routerLink]="['/jams', game.jam.id]">← {{ game.jam.name }}</a>
        <h1>{{ game.title }}</h1>
        <p class="muted">{{ t().scoreUnits[game.unit] }} · {{ t().directions[game.direction] }}</p>
      </div>
      <app-status [state]="feed()" />
      <div class="columns">
        <section>
          <app-board
            [jamId]="game.jam.id"
            [rows]="game.entries"
            [unit]="game.unit"
            [total]="game.total"
            [pending]="feed().pending"
          />
        </section>
        <section>
          <div class="section-header">
            <h2>
              {{ t().achievements }}
              <span class="count">({{ i18n.number(game.achievements.length) }})</span>
            </h2>
          </div>
          <ul class="list">
            @for (badge of game.achievements; track badge.identifier) {
              <li class="stack tight">
                <h3>{{ badge.name }}</h3>
                @if (badge.description) {
                  <p class="description">{{ badge.description }}</p>
                }
                <small>
                  @if (badge.rarity !== null) {
                    {{ t().rarity }} <strong>{{ i18n.percent(badge.rarity) }}</strong> ({{
                      i18n.number(badge.unlocks)
                    }}/{{ i18n.number(badge.players) }})
                  } @else {
                    {{ t().noRarity }}
                  }
                </small>
              </li>
            } @empty {
              <li class="empty">{{ t().noAchievements }}</li>
            }
          </ul>
        </section>
      </div>
    } @else {
      <app-status [state]="feed()" />
    }
  `,
  styles: `
    ul {
      border-top: 1px solid var(--rule);
    }
    li {
      padding-block: 0.9rem;
      font-size: 0.94rem;
    }
  `,
})
export class GameView {
  protected readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly feed = live<GamePage>((params) => {
    const id = params.get('game');
    return validId(id) ? '/api/games/' + id : null;
  }, true);

  constructor() {
    pageTitle(() => this.feed().data?.title ?? this.t().games);
  }
}
