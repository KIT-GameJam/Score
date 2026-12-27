import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { JamList } from '../models';
import { live, pageTitle } from './feed';
import { Status } from './status';

@Component({
  imports: [RouterLink, Status],
  template: `
    <div class="hero">
      <div class="stack">
        <h1>{{ t().homeTitle }}</h1>
        <p>{{ t().homeIntro }}</p>
      </div>
      <img src="podium.svg" width="480" height="240" alt="" />
    </div>
    @if (feed().data; as data) {
      <div class="section-header row split">
        <h2>{{ t().browse }}</h2>
        <app-status [state]="feed()" />
      </div>
      @if (data.jams.length) {
        <ul class="panel list">
          @for (jam of data.jams; track jam.id) {
            <li>
              <a class="item" [routerLink]="['/jams', jam.id]">
                <span class="details">
                  <strong>{{ jam.name }}</strong>
                  <span
                    >{{ t().games }} <b>{{ i18n.number(jam.game_count) }}</b></span
                  >
                  <span
                    >{{ t().players }} <b>{{ i18n.number(jam.player_count) }}</b></span
                  >
                </span>
              </a>
            </li>
          }
        </ul>
      } @else {
        <div class="panel empty">
          <h2>{{ t().noJams }}</h2>
          <p>{{ t().noJamsText }}</p>
        </div>
      }
    } @else {
      <app-status [state]="feed()" />
    }
  `,
  styles: `
    .details {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 8rem 9rem;
      align-items: center;
      gap: 1rem;
    }
    .details > span {
      color: var(--muted);
      font-size: 0.92rem;
    }
    b {
      color: var(--ink);
      margin-left: 0.3rem;
    }
    strong {
      font-size: 1.2rem;
      letter-spacing: -0.03em;
    }
    @media (max-width: 40rem) {
      .details {
        grid-template-columns: auto 1fr;
        gap: 0.2rem 1rem;
      }
      strong {
        grid-column: span 2;
      }
    }
  `,
})
export class Home {
  protected readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly feed = live<JamList>(() => '/api/jams');

  constructor() {
    pageTitle(() => this.t().homeTitle);
  }
}
