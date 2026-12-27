import { Component, computed, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { Standing, GamePage, Unit } from '../models';

type Row = Standing | GamePage['entries'][number];

@Component({
  selector: 'app-board',
  imports: [RouterLink],
  template: `
    <div class="section-header">
      <h2 id="board-title">
        {{ unit() ? t().highScores : t().leaderboard }}
        <span class="count">({{ i18n.number(rows().length) }})</span>
      </h2>
      @if (rows().length) {
        <input
          type="search"
          maxlength="32"
          autocomplete="off"
          [attr.aria-label]="t().findName"
          [placeholder]="t().findName"
          [value]="query()"
          (input)="query.set(field.value)"
          #field
        />
      }
    </div>
    @if (rows().length) {
      <table aria-labelledby="board-title">
        <thead>
          <tr>
            <th scope="col">{{ t().rank }}</th>
            <th scope="col">{{ t().player }}</th>
            <th scope="col">{{ unit() ? t().highscore : t().points }}</th>
          </tr>
        </thead>
        <tbody>
          @for (row of filtered(); track row.name) {
            <tr>
              <td>
                <span [attr.data-rank]="row.rank">{{ i18n.number(row.rank) }}</span>
              </td>
              <th scope="row">
                <a [routerLink]="['/jams', jamId(), 'players', row.name]">{{ row.name }}</a>
              </th>
              <td>
                {{ 'total' in row ? i18n.number(row.total) : i18n.score(row.value, unit()!) }}
              </td>
            </tr>
          } @empty {
            <tr>
              <td class="empty" colspan="3">{{ t().noMatches }}</td>
            </tr>
          }
        </tbody>
      </table>
    } @else {
      <p class="empty">{{ unit() ? t().noResults : t().noPlayers }}</p>
    }
  `,
  styles: `
    input {
      max-width: 13rem;
    }
    th:first-child,
    td:first-child:not(.empty) {
      width: 4.4rem;
      text-align: right;
      color: var(--muted);
    }
    th:last-child,
    td:last-child:not(.empty) {
      width: 38%;
      text-align: right;
      font-weight: 650;
    }
    tbody th {
      padding-block: 0;
    }
    tbody a {
      display: block;
      padding-block: 0.65rem;
    }
    [data-rank='1'],
    [data-rank='2'],
    [data-rank='3'] {
      font-weight: 700;
      color: var(--ink);
    }
    @media (max-width: 32rem) {
      input {
        max-width: none;
      }
      th:first-child,
      td:first-child:not(.empty) {
        width: 3.4rem;
      }
      tbody {
        font-size: 0.94rem;
      }
    }
  `,
})
export class Board {
  readonly jamId = input.required<number>();
  readonly rows = input.required<readonly Row[]>();
  readonly unit = input<Unit>();
  protected readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly query = signal('');
  protected readonly filtered = computed(() => {
    const term = this.query().trim().toUpperCase();
    return term ? this.rows().filter((row) => row.name.includes(term)) : this.rows();
  });
}
