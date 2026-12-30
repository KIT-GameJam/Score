import { DOCUMENT, ViewportScroller } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { afterRenderEffect, effect, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, ParamMap, Router, Scroll } from '@angular/router';
import {
  catchError,
  distinctUntilChanged,
  EMPTY,
  exhaustMap,
  filter,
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
  pending?: boolean;
}

export function validId(value: string | null): value is string {
  return !!value && /^[1-9][0-9]*$/.test(value) && Number.isSafeInteger(Number(value));
}

export function pageTitle(title: () => string): void {
  const service = inject(Title);
  effect(() => service.setTitle(title() + ' · Score'));
}

export function boardParams(params: ParamMap) {
  const page = params.get('page');
  return {
    page: validId(page) ? Number(page) : 1,
    q: params.get('q')?.trim() || '',
  };
}

function boardUrl(path: string, params: ParamMap): string {
  const { page, q } = boardParams(params);
  const query = new URLSearchParams();
  if (page > 1) query.set('page', String(page));
  if (q) query.set('q', q);
  return query.size ? path + '?' + query.toString() : path;
}

// The route owns its last good response. Replacing the route clears it immediately.
// Pausing a hidden tab, on the other hand, should retain the page.
export function live<T>(endpoint: (params: ParamMap) => string | null, paged = false) {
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

  // Load immediately. Offset the first refresh once so tabs opened
  // together do not keep polling the server at the same instant.
  const poll = (url: string) =>
    visible.pipe(
      switchMap((shown) =>
        shown
          ? timer(3000 + Math.floor(Math.random() * 1500), 3000).pipe(
              startWith(0),
              exhaustMap(() =>
                http.get<T>(url, { timeout: 8000 }).pipe(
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
      startWith<Feed<T>>({ ...empty, pending: true }),
    );
  const feed = toSignal(
    route.paramMap.pipe(
      map(endpoint),
      distinctUntilChanged(),
      switchMap((path) => {
        if (!path) return of(unavailable);
        const urls = paged
          ? route.queryParamMap.pipe(map((params) => boardUrl(path, params)))
          : of(path);
        return urls.pipe(
          distinctUntilChanged(),
          switchMap(poll),
          scan((last, next) => {
            // A new query keeps the search field mounted without showing stale ranks.
            if (next.pending) return { ...next, data: last.data };
            if (next.error === 'delayed') return { ...last, error: next.error };
            return next;
          }, empty),
        );
      }),
    ),
    { requireSync: true },
  );

  // Back can fire before the response gives the page enough height to scroll.
  // Restore once after rendering, never on a subsequent poll.
  const viewport = inject(ViewportScroller);
  const scroll = toSignal(inject(Router).events.pipe(filter((event) => event instanceof Scroll)));
  let restored: Scroll | undefined;
  afterRenderEffect(() => {
    const event = scroll();
    if (event?.position && event !== restored && feed().data && !feed().pending) {
      restored = event;
      viewport.scrollToPosition(event.position);
    }
  });
  return feed;
}
