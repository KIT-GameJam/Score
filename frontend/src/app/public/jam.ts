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
        <h1>{{ jam.name }}</h1>
      </div>
      <app-status [state]="feed()" />
      <div class="columns">
        <section>
          <app-board [jamId]="jam.id" [rows]="jam.standings" />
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
