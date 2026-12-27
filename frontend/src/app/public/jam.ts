import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { JamPage } from '../models';
import { Board } from './board';
import { live, pageTitle, validId } from './feed';
import { Status } from './status';

@Component({
  imports: [Board, RouterLink, Status],
  template: `
    @if (feed().data; as jam) {
      <div class="page-header">
        <a routerLink="/">← {{ t().back }}</a>
        <div class="row split">
          <h1>{{ jam.name }}</h1>
          <app-status [state]="feed()" />
        </div>
      </div>
      <div class="columns">
        <section>
          <div class="section-header row">
            <h2>{{ t().leaderboard }}</h2>
            <span class="count">{{ i18n.number(jam.standings.length) }}</span>
          </div>
          <app-board [jamId]="jam.id" [rows]="jam.standings" />
        </section>
        <section>
          <div class="section-header row">
            <h2>{{ t().games }}</h2>
            <span class="count">{{ i18n.number(jam.games.length) }}</span>
          </div>
          <ul class="panel list">
            @for (game of jam.games; track game.id) {
              <li>
                <a class="item" [routerLink]="['/games', game.id]">
                  <span class="stack tight">
                    <strong>{{ game.title }}</strong>
                    <small>{{ t().players }} · {{ i18n.number(game.player_count) }}</small>
                  </span>
                </a>
              </li>
            } @empty {
              <li class="empty">{{ t().noGames }}</li>
            }
          </ul>
        </section>
      </div>
    } @else {
      <app-status [state]="feed()" />
    }
  `,
})
export class JamView {
  protected readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly feed = live<JamPage>((params) => {
    const id = params.get('jam');
    return validId(id) ? '/api/jams/' + id : null;
  });

  constructor() {
    pageTitle(() => this.feed().data?.name ?? this.t().jams);
  }
}
