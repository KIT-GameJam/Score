import { DOCUMENT, NgTemplateOutlet } from '@angular/common';
import {
  afterNextRender,
  afterRenderEffect,
  Component,
  computed,
  ElementRef,
  inject,
  Injector,
  input,
  OnChanges,
  SimpleChanges,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { debounceTime, map, Subject, switchMap } from 'rxjs';
import { LanguageService } from '../language';
import { Standing, GamePage, Unit } from '../models';
import { boardParams } from './feed';

type Row = Standing | GamePage['entries'][number];

@Component({
  selector: 'app-board',
  imports: [RouterLink, NgTemplateOutlet],
  template: `
    @let page = params().page;
    @let q = params().q;
    <div class="section-header">
      <h2 id="board-title" #heading tabindex="-1">
        {{ unit() ? t().highScores : t().leaderboard }}
        @if (!pending()) {
          <span class="count">({{ i18n.number(total()) }})</span>
        }
      </h2>
      @if (total() || q || pending()) {
        <input
          type="search"
          maxlength="32"
          autocomplete="off"
          [attr.aria-label]="t().findName"
          [placeholder]="t().findName"
          (input)="search.next(field.value)"
          #field
        />
      }
    </div>
    <ng-template #pager>
      @if (pages() > 1) {
        <nav class="row split small" aria-labelledby="board-title">
          @if (page > 1) {
            <a
              rel="prev"
              routerLink="."
              [queryParams]="{ page: page - 1, q: q || null }"
              (click)="focusHeading($event, heading)"
              >← {{ t().previous }}</a
            >
          }
          <span aria-current="page">{{ t().page(i18n.number(page), i18n.number(pages())) }}</span>
          @if (page < pages()) {
            <a
              rel="next"
              routerLink="."
              [queryParams]="{ page: page + 1, q: q || null }"
              (click)="focusHeading($event, heading)"
              >{{ t().next }} →</a
            >
          }
        </nav>
      }
    </ng-template>
    @if (pending()) {
      <p class="empty" role="status">{{ t().loading }}</p>
    } @else if (rows().length) {
      <ng-container *ngTemplateOutlet="pager" />
      <table aria-labelledby="board-title">
        <thead>
          <tr>
            <th scope="col">{{ t().rank }}</th>
            <th scope="col">{{ t().player }}</th>
            <th scope="col">{{ unit() ? t().highscore : t().points }}</th>
          </tr>
        </thead>
        <tbody>
          @for (row of rows(); track row.name) {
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
          }
        </tbody>
      </table>
      <ng-container *ngTemplateOutlet="pager" />
    } @else if (page > 1) {
      <p class="empty">
        {{ t().missingPage }}
        <a
          routerLink="."
          [queryParams]="{ q: q || null }"
          (click)="focusHeading($event, heading)"
          >{{ t().firstPage }}</a
        >
      </p>
    } @else {
      <p class="empty">{{ q ? t().noMatches : unit() ? t().noResults : t().noPlayers }}</p>
    }
  `,
  styles: `
    input {
      max-width: 13rem;
    }
    nav {
      gap: 0.6rem;
      padding-block: 0.5rem;
    }
    nav a {
      padding-block: 0.4rem;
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
export class Board implements OnChanges {
  readonly jamId = input.required<number>();
  readonly rows = input.required<readonly Row[]>();
  readonly total = input.required<number>();
  readonly pending = input<boolean>();
  readonly unit = input<Unit>();
  protected readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly pages = computed(() => Math.ceil(this.total() / 100));
  protected readonly search = new Subject<string>();
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly document = inject(DOCUMENT);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);
  private readonly field = viewChild<ElementRef<HTMLInputElement>>('field');
  protected readonly params = toSignal(this.route.queryParamMap.pipe(map(boardParams)), {
    requireSync: true,
  });

  constructor() {
    // A page change can cancel a draft while leaving q identical. Restore
    // the actual field, even when Angular would skip an unchanged binding.
    afterRenderEffect(() => {
      const { q } = this.params();
      const field = this.field()?.nativeElement;
      if (field && field.value !== q) field.value = q;
    });
    // Cancel a pending keystroke if the visitor clicks a page link or uses Back.
    this.route.queryParamMap
      .pipe(
        switchMap(() => this.search.pipe(debounceTime(250))),
        takeUntilDestroyed(),
      )
      .subscribe((value) => {
        // The board stays mounted while a lazy destination loads.
        if (this.router.currentNavigation()) return;
        void this.router.navigate([], {
          relativeTo: this.route,
          queryParams: { q: value.trim() || null },
          replaceUrl: true,
          scroll: 'manual',
        });
      });
  }

  ngOnChanges(changes: SimpleChanges): void {
    // Moving a tracked row can detach its focused link until the next render.
    const active = this.document.activeElement;
    if (
      !changes['rows'] ||
      !(active instanceof HTMLAnchorElement) ||
      !this.element.nativeElement.contains(active)
    )
      return;
    afterNextRender(
      () => {
        if (active.isConnected && this.document.activeElement === this.document.body) {
          active.focus({ preventScroll: true });
        }
      },
      { injector: this.injector },
    );
  }

  protected focusHeading(event: MouseEvent, heading: HTMLElement): void {
    if (event.button || event.ctrlKey || event.shiftKey || event.altKey || event.metaKey) return;
    heading.focus({ preventScroll: true });
  }
}
