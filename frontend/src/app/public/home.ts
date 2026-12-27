import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { JamList } from '../models';
import { live, pageTitle } from './feed';
import { Status } from './status';

@Component({
  imports: [RouterLink, Status],
  template: `
    <div class="columns">
      <section>
        <h1 class="page-header">{{ t().homeTitle }}</h1>
        <app-status [state]="feed()" />
        @if (feed().data; as data) {
          @if (data.jams.length) {
            <table class="directory" [attr.aria-label]="t().jams">
              <thead>
                <tr>
                  <th scope="col">{{ t().jam }}</th>
                  <th scope="col">{{ t().games }}</th>
                  <th scope="col">{{ t().players }}</th>
                </tr>
              </thead>
              <tbody>
                @for (jam of data.jams; track jam.id) {
                  <tr>
                    <th scope="row">
                      <a [routerLink]="['/jams', jam.id]">{{ jam.name }}</a>
                    </th>
                    <td>{{ i18n.number(jam.game_count) }}</td>
                    <td>{{ i18n.number(jam.player_count) }}</td>
                  </tr>
                }
              </tbody>
            </table>
          } @else {
            <div class="empty">
              <h2>{{ t().noJams }}</h2>
              <p>{{ t().noJamsText }}</p>
            </div>
          }
        }
      </section>
      <aside class="stack">
        <img src="podium.svg" width="192" height="96" alt="" />
        <h2>{{ t().scoring }}</h2>
        <p>{{ t().homeIntro }}</p>
        <p>{{ t().pointsHint }}</p>
        <a routerLink="/dashboard">{{ t().registerLink }}</a>
      </aside>
    </div>
  `,
  styles: `
    aside {
      font-size: 0.96rem;
      gap: 0.75rem;
    }
    aside a {
      width: fit-content;
      font-weight: 600;
    }
    img {
      margin-bottom: 0.45rem;
    }
    @media (max-width: 48rem) {
      img {
        display: none;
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
