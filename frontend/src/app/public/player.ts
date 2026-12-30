import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { PlayerPage } from '../models';
import { live, pageTitle, validId } from './feed';
import { Status } from './status';

@Component({
  imports: [RouterLink, Status],
  template: `
    @if (feed().data; as player) {
      <div class="page-header">
        <a class="back" [routerLink]="['/jams', player.jam.id]">← {{ player.jam.name }}</a>
        <div class="row split">
          <h1>{{ player.name }}</h1>
          <div class="total">
            {{ t().jamTotal }} <strong>{{ i18n.number(player.total) }}</strong>
          </div>
        </div>
        <p class="muted small">{{ t().shared(player.name) }}</p>
      </div>
      <app-status [state]="feed()" />
      @if (player.games.length) {
        <table [attr.aria-label]="t().gamesPlayed">
          <thead>
            <tr>
              <th scope="col">{{ t().title }}</th>
              <th scope="col">{{ t().progress }}</th>
              <th scope="col">{{ t().highscore }}</th>
              <th scope="col">{{ t().achievements }}</th>
            </tr>
          </thead>
          <tbody>
            @for (game of player.games; track game.id) {
              <tr>
                <th scope="row">
                  <a [routerLink]="['/games', game.id]">{{ game.title }}</a>
                </th>
                <td>
                  <small aria-hidden="true">{{ t().progress }}</small>
                  {{ i18n.percent(game.progress) }}
                  <progress
                    [attr.aria-label]="t().progress"
                    max="100"
                    [value]="game.progress"
                  ></progress>
                </td>
                <td>
                  <small aria-hidden="true">{{ t().highscore }}</small>
                  {{ game.highscore === null ? t().noBest : i18n.score(game.highscore, game.unit) }}
                </td>
                <td>
                  <small aria-hidden="true">{{ t().achievements }}</small>
                  <ul class="list">
                    @for (badge of game.achievements; track badge.identifier) {
                      <li>
                        <strong>{{ badge.name }}</strong>
                        @if (badge.description) {
                          <small class="description">{{ badge.description }}</small>
                        }
                      </li>
                    } @empty {
                      <li>—</li>
                    }
                  </ul>
                </td>
              </tr>
            }
          </tbody>
        </table>
      } @else {
        <p class="empty">{{ t().noGames }}</p>
      }
    } @else {
      <app-status [state]="feed()" />
    }
  `,
  styles: `
    .total {
      color: var(--muted);
      font-size: 0.94rem;
    }
    .total strong {
      color: var(--ink);
      margin-left: 0.35rem;
      font-size: 1.4rem;
    }
    tbody th,
    td {
      vertical-align: top;
      padding-block: 1rem;
    }
    thead th:nth-child(2) {
      width: 17%;
    }
    thead th:last-child {
      width: 36%;
    }
    li small {
      display: block;
    }
    .list > li + li {
      margin-top: 0.55rem;
      border: 0;
    }
    progress {
      accent-color: var(--red);
      display: block;
      margin-top: 0.25rem;
      width: 100%;
      height: 0.65rem;
    }
    td > small {
      display: none;
    }
    @media (max-width: 46rem) {
      thead {
        position: absolute;
        clip-path: inset(50%);
        width: 1px;
        height: 1px;
        overflow: hidden;
      }
      tbody tr {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        padding-block: 1.1rem;
        border-top: 1px solid var(--rule);
        gap: 0.8rem 1rem;
      }
      th[scope='row'],
      td:last-child {
        grid-column: span 2;
      }
      tbody th,
      td {
        padding: 0;
        border: 0;
      }
      td > small {
        display: block;
        margin-bottom: 0.15rem;
      }
    }
  `,
})
export class PlayerView {
  protected readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly feed = live<PlayerPage>((params) => {
    const jam = params.get('jam');
    const name = params.get('name');
    return validId(jam) && name && /^[a-zA-Z0-9]{3,32}$/.test(name)
      ? '/api/jams/' + jam + '/players/' + name.toUpperCase()
      : null;
  });

  constructor() {
    pageTitle(() => this.feed().data?.name ?? this.t().player);
  }
}
