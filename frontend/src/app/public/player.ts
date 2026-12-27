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
        <a [routerLink]="['/jams', player.jam.id]">← {{ player.jam.name }}</a>
        <div class="row split">
          <h1>{{ player.name }}</h1>
          <app-status [state]="feed()" />
        </div>
        <p class="muted">{{ t().shared }}</p>
      </div>
      <div class="section-header row split">
        <h2>{{ t().gamesPlayed }}</h2>
        <strong class="total">{{ t().jamTotal }} · {{ i18n.number(player.total) }}</strong>
      </div>
      <ul class="panel list">
        @for (game of player.games; track game.id) {
          <li class="pad">
            <h3>
              <a [routerLink]="['/games', game.id]">{{ game.title }}</a>
            </h3>
            <dl>
              <div>
                <dt>{{ t().progress }}</dt>
                <dd>{{ i18n.percent(game.progress) }}</dd>
                <progress
                  [attr.aria-label]="t().progress"
                  max="100"
                  [value]="game.progress"
                ></progress>
              </div>
              <div>
                <dt>{{ t().highscore }}</dt>
                <dd>
                  {{ game.highscore === null ? t().noBest : i18n.score(game.highscore, game.unit) }}
                </dd>
              </div>
              <div>
                <dt>{{ t().achievements }}</dt>
                <dd>
                  <ul class="list">
                    @for (badge of game.achievements; track badge.identifier) {
                      <li>
                        {{ badge.name }}
                        @if (badge.description) {
                          <small>{{ badge.description }}</small>
                        }
                      </li>
                    } @empty {
                      <li>—</li>
                    }
                  </ul>
                </dd>
              </div>
            </dl>
          </li>
        } @empty {
          <li class="empty">{{ t().noGames }}</li>
        }
      </ul>
    } @else {
      <app-status [state]="feed()" />
    }
  `,
  styles: `
    .total {
      font-size: 1.13rem;
    }
    dl {
      display: grid;
      grid-template-columns: 1fr 1.15fr 1.6fr;
      gap: 1.5rem;
      margin: 0.85rem 0 0;
    }
    dt {
      color: var(--muted);
      font-size: 0.875rem;
    }
    dd {
      margin: 0.25rem 0 0;
      font-weight: 700;
    }
    small {
      display: block;
      font-weight: 500;
    }
    dd li + li {
      margin-top: 0.5rem;
      padding-top: 0.5rem;
    }
    progress {
      accent-color: var(--red);
      display: block;
      margin-top: 0.4rem;
      width: 100%;
      height: 0.6rem;
    }
    @media (max-width: 40rem) {
      dl {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 1rem;
      }
      dl div:last-child {
        grid-column: span 2;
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
