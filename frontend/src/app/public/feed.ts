import { DOCUMENT } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { effect, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, ParamMap } from '@angular/router';
import {
  catchError,
  distinctUntilChanged,
  EMPTY,
  exhaustMap,
  fromEvent,
  map,
  of,
  scan,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

export interface Feed<T> {
  data: T | null;
  error: 'unavailable' | 'delayed' | null;
}

export function validId(value: string | null): value is string {
  return !!value && /^[1-9][0-9]*$/.test(value) && Number.isSafeInteger(Number(value));
}

export function pageTitle(title: () => string): void {
  const service = inject(Title);
  effect(() => service.setTitle(title() + ' · Score'));
}

// The route owns its last good response. Replacing the route clears it immediately.
// Pausing a hidden tab, on the other hand, should retain the page.
export function live<T>(endpoint: (params: ParamMap) => string | null) {
  const document = inject(DOCUMENT);
  const http = inject(HttpClient);
  const route = inject(ActivatedRoute);
  const empty: Feed<T> = { data: null, error: null };
  const unavailable: Feed<T> = { data: null, error: 'unavailable' };
  const visible = fromEvent(document, 'visibilitychange').pipe(
    startWith(null),
    map(() => document.visibilityState !== 'hidden'),
    distinctUntilChanged(),
  );

  return toSignal(
    route.paramMap.pipe(
      map(endpoint),
      distinctUntilChanged(),
      switchMap((path) => {
        if (!path) return of(unavailable);
        return visible.pipe(
          switchMap((shown) =>
            shown
              ? timer(0, 3000).pipe(
                  exhaustMap(() =>
                    http.get<T>(path, { timeout: 8000 }).pipe(
                      map((data): Feed<T> => ({ data, error: null })),
                      catchError((e: HttpErrorResponse) =>
                        of<Feed<T>>(
                          [400, 403, 404, 410].includes(e.status)
                            ? unavailable
                            : { data: null, error: 'delayed' },
                        ),
                      ),
                    ),
                  ),
                )
              : EMPTY,
          ),
          scan(
            (last, next) => (next.error === 'delayed' ? { ...last, error: next.error } : next),
            empty,
          ),
          startWith(empty),
        );
      }),
    ),
    { requireSync: true },
  );
}
