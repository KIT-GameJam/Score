import { Component, computed, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { Standing, GamePage, Unit } from '../models';

type Row = Standing | GamePage['entries'][number];

@Component({
  selector: 'app-board',
  imports: [RouterLink],
  template: `
    @if (rows().length) {
      <div class="panel">
        <div class="search">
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
        </div>
        <table>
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
                <td>
                  <a [routerLink]="['/jams', jamId(), 'players', row.name]">{{ row.name }}</a>
                </td>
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
      </div>
    } @else {
      <p class="panel empty">{{ unit() ? t().noResults : t().noPlayers }}</p>
    }
  `,
  styles: `
    .search {
      padding: 0.85rem 1rem;
    }
    table {
      text-align: left;
      border-collapse: collapse;
      width: 100%;
      table-layout: fixed;
    }
    th {
      font-size: 0.83rem;
      color: var(--muted);
      background: var(--wash);
    }
    td,
    th {
      padding: 0.65rem 0.5rem;
      border-top: 1px solid var(--rule);
    }
    td {
      font-weight: 700;
    }
    th:first-child,
    td:first-child {
      width: 4.2rem;
      text-align: center;
    }
    th:last-child,
    td:last-child:not(.empty) {
      text-align: right;
      width: 39%;
      padding-right: 1rem;
    }
    a {
      color: var(--ink);
      text-decoration: underline;
      text-decoration-color: #c3bdc6;
    }
    a:hover,
    a:focus-visible {
      color: var(--red);
      text-decoration: underline;
    }
    td span {
      display: inline-block;
      min-width: 1.8rem;
      padding: 0.1rem 0.24rem;
      border-radius: 0.3rem;
      font-size: 0.92rem;
      color: var(--muted);
    }
    [data-rank='1'] {
      background: var(--gold);
      color: #5f3b00;
    }
    [data-rank='2'] {
      background: #e3e7ed;
      color: #413c51;
    }
    [data-rank='3'] {
      background: #ffd8bd;
      color: #74330b;
    }
    @media (max-width: 29rem) {
      td,
      th {
        padding-inline: 0.25rem;
      }
      td {
        font-size: 0.9rem;
      }
      th:first-child,
      td:first-child {
        width: 3.3rem;
      }
      th:last-child,
      td:last-child:not(.empty) {
        padding-right: 0.65rem;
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
