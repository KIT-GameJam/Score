import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { JamList } from '../models';
import { live, pageTitle } from './feed';
import { Status } from './status';

@Component({
  imports: [RouterLink, Status],
  template: `
    <div class="heading row split">
      <h1>{{ t().homeTitle }}</h1>
      <img src="podium.svg" width="136" height="68" alt="" />
    </div>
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
        <p class="empty">{{ t().noJams }}</p>
      }
    }
  `,
  styles: `
    .heading {
      flex-wrap: nowrap;
      margin-bottom: 1.15rem;
    }
    img {
      width: clamp(5rem, 14vw, 8.5rem);
      height: auto;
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
