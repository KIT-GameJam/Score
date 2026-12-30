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
        <a class="back" routerLink="/">← {{ t().back }}</a>
        <div class="row split">
          <h1>{{ jam.name }}</h1>
          @if (jam.registration === 'unavailable') {
            <small>{{ t().registrationUnavailable }}</small>
          } @else {
            <a class="button" [routerLink]="['/dashboard/jams', jam.id]">{{
              jam.registration === 'owned' ? t().manageGame : t().registerLink
            }}</a>
          }
        </div>
      </div>
      <app-status [state]="feed()" />
      <div class="columns">
        <section>
          <app-board
            [jamId]="jam.id"
            [rows]="jam.standings"
            [total]="jam.total"
            [pending]="feed().pending"
          />
        </section>
        <section>
          <div class="section-header">
            <h2>
              {{ t().games }} <span class="count">({{ i18n.number(jam.games.length) }})</span>
            </h2>
          </div>
          @if (jam.games.length) {
            <table class="directory" [attr.aria-label]="t().games">
              <thead>
                <tr>
                  <th scope="col">{{ t().title }}</th>
                  <th scope="col">{{ t().players }}</th>
                </tr>
              </thead>
              <tbody>
                @for (game of jam.games; track game.id) {
                  <tr>
                    <th scope="row">
                      <a [routerLink]="['/games', game.id]">{{ game.title }}</a>
                    </th>
                    <td>{{ i18n.number(game.player_count) }}</td>
                  </tr>
                }
              </tbody>
            </table>
          } @else {
            <p class="empty">{{ t().noGames }}</p>
          }
          <details class="small">
            <summary>{{ t().scoring }}</summary>
            <p>{{ t().pointsHint }}</p>
          </details>
        </section>
      </div>
    } @else {
      <app-status [state]="feed()" />
    }
  `,
  styles: `
    .directory th:last-child {
      width: 5.25rem;
    }
    details {
      margin-top: 1rem;
      color: var(--muted);
    }
    summary {
      width: fit-content;
      cursor: pointer;
    }
    p {
      margin-top: 0.4rem;
    }
  `,
})
export class JamView {
  protected readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly feed = live<JamPage>((params) => {
    const id = params.get('jam');
    return validId(id) ? '/api/jams/' + id : null;
  }, true);

  constructor() {
    pageTitle(() => this.feed().data?.name ?? this.t().jams);
  }
}
