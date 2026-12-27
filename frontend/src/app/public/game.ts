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
        <a [routerLink]="['/jams', game.jam.id]">← {{ game.jam.name }}</a>
        <div class="row split">
          <h1>{{ game.title }}</h1>
          <app-status [state]="feed()" />
        </div>
        <p class="muted">
          {{ t().units[game.unit] }} · {{ game.direction === 'higher' ? t().high : t().low }}
        </p>
      </div>
      <div class="columns">
        <section>
          <div class="section-header row">
            <h2>{{ t().highScores }}</h2>
            <span class="count">{{ i18n.number(game.entries.length) }}</span>
          </div>
          <app-board [jamId]="game.jam.id" [rows]="game.entries" [unit]="game.unit" />
        </section>
        <section>
          <div class="section-header row">
            <h2>{{ t().achievements }}</h2>
            <span class="count">{{ i18n.number(game.achievements.length) }}</span>
          </div>
          <ul class="panel list">
            @for (badge of game.achievements; track badge.identifier) {
              <li class="stack tight pad">
                <h3>{{ badge.name }}</h3>
                @if (badge.description) {
                  <p class="muted small">{{ badge.description }}</p>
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
})
export class GameView {
  protected readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly feed = live<GamePage>((params) => {
    const id = params.get('game');
    return validId(id) ? '/api/games/' + id : null;
  });

  constructor() {
    pageTitle(() => this.feed().data?.title ?? this.t().games);
  }
}
