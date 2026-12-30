import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { computed, DestroyRef, inject, Injectable, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { finalize, forkJoin, map, Observable, of, switchMap } from 'rxjs';
import { copy, ErrorCode } from '../copy';
import {
  Achievement,
  Environment,
  GameSettings,
  JamList,
  JamPreview,
  KeyAction,
  OwnerGame,
  ResetScope,
  Session,
} from '../models';

interface ChangeBody {
  settings: Omit<GameSettings, 'id'>;
  achievements: Achievement & { create: boolean };
  reset: { environment: 'development'; scope: ResetScope };
}

type Section = 'load' | 'register' | 'keys' | 'logout' | keyof ChangeBody;
type Message = 'saved' | 'created' | 'revoked' | 'resetDone';

interface Notice {
  section: Section;
  error?: ErrorCode;
  message?: Message;
}

const requestOptions = { timeout: 15_000 };

function errorCode(error: HttpErrorResponse): ErrorCode {
  const code = error.error?.error?.code;
  if (typeof code === 'string' && Object.hasOwn(copy.en.errors, code)) return code as ErrorCode;
  if (error.status === 401) return 'unauthorized';
  if (error.status === 403) return 'forbidden';
  return 'internal_error';
}

// Scoped to the dashboard. Never persist an API key in application state.
@Injectable()
export class DashboardStore {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly games = signal<OwnerGame[]>([]);
  readonly jams = signal<JamPreview[]>([]);
  readonly jamId = inject(ActivatedRoute).snapshot.paramMap.get('jam');
  readonly navigating = inject(Router).currentNavigation;
  readonly session = signal<Session | null>(null);
  private readonly pending = signal<Section | null>(null);
  readonly busy = computed(() => this.pending() !== null);
  readonly saving = computed(() => this.busy() && this.pending() !== 'load');
  readonly keyVisible = signal(false);
  readonly notice = signal<Notice | null>(null);

  readonly owned = this.games.asReadonly();
  // Only an exact match may open a jam-specific registration or an existing game.
  readonly jam = computed(() => this.jams().find((jam) => String(jam.id) === this.jamId));
  readonly unavailable = computed(() => {
    if (this.jamId === null) return false;
    const jam = this.jam();
    return (
      !jam ||
      jam.registration === 'unavailable' ||
      (jam.registration === 'owned' && !this.current())
    );
  });
  readonly current = computed(() => {
    if (this.jamId === null) return this.games().length === 1 ? this.games()[0] : undefined;
    return this.games().find((game) => game.jam.id === this.jam()?.id);
  });

  load(done?: () => void): void {
    const data = this.http.get<Session>('/api/session', requestOptions).pipe(
      switchMap((session) => {
        if (!session.user && this.jamId === null) return of({ session, jams: [], games: [] });
        return forkJoin({
          jams: this.http.get<JamList>('/api/jams', requestOptions),
          dashboard: session.user
            ? this.http.get<{ games: OwnerGame[] }>('/api/dashboard', requestOptions)
            : of({ games: [] }),
        }).pipe(map(({ jams, dashboard }) => ({ session, ...jams, ...dashboard })));
      }),
    );
    this.run('load', data, ({ session, jams, games }) => {
      this.session.set(session);
      this.jams.set(jams);
      this.games.set(games);
      done?.();
    });
  }

  logout(done: () => void): void {
    this.run('logout', this.http.post('/api/logout', {}, requestOptions), () => {
      this.session.update((session) => session && { ...session, user: null });
      this.games.set([]);
      this.jams.update((jams) => jams.map((jam) => ({ ...jam, registration: 'open' })));
      done();
    });
  }

  register(title: string, done?: () => void): void {
    const jam = this.jam();
    if (jam?.registration !== 'open' || this.current() || !this.session()?.user) return;
    const request = this.http.post<OwnerGame>(
      '/api/dashboard/games',
      { jam_id: jam.id, title },
      requestOptions,
    );
    this.run('register', request, (game) => {
      this.games.update((games) => [...games, game]);
      this.notice.set({ section: 'settings', message: 'created' });
      done?.();
    });
  }

  change<S extends keyof ChangeBody>(
    section: S,
    body: ChangeBody[S],
    done?: (game: OwnerGame) => void,
  ): void {
    const game = this.current();
    if (!game) return;
    const url = '/api/dashboard/games/' + game.id + '/' + section;
    this.run(section, this.http.post<OwnerGame>(url, body, requestOptions), (game) => {
      this.replace(game);
      done?.(game);
      this.notice.set({ section, message: section === 'reset' ? 'resetDone' : 'saved' });
    });
  }

  key(environment: Environment, action: KeyAction, reveal: (key: string) => void): void {
    const game = this.current();
    if (!game) return;
    const url = '/api/dashboard/games/' + game.id + '/keys';
    const request = this.http.post<{ game: OwnerGame; key: string | null }>(
      url,
      {
        environment,
        action,
      },
      requestOptions,
    );
    this.run('keys', request, ({ game, key }) => {
      this.replace(game);
      if (key) reveal(key);
      else this.notice.set({ section: 'keys', message: 'revoked' });
    });
  }

  private replace(updated: OwnerGame): void {
    this.games.update((games) => games.map((game) => (game.id === updated.id ? updated : game)));
  }

  private run<T>(section: Section, request: Observable<T>, onSuccess: (value: T) => void): void {
    if (this.busy() || this.keyVisible() || (section !== 'load' && this.navigating())) return;
    this.pending.set(section);
    this.notice.set(null);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.pending.set(null)),
      )
      .subscribe({
        next: onSuccess,
        error: (e: HttpErrorResponse) => {
          const error = e.status === 0 && section !== 'load' ? 'unconfirmed' : errorCode(e);
          if (section === 'achievements' && error === 'achievement_limit') {
            // Another tab filled the last slot. Keep the editor and its draft.
            const game = this.current();
            if (game) this.replace({ ...game, achievement_count: game.achievement_limit });
          }
          if (section === 'settings' && error === 'board_not_empty') {
            // A score arrived after the form loaded. Keep the title draft and
            // show the server's locked values without replaying the save.
            const game = this.current();
            const saved = e.error as Partial<GameSettings>;
            if (game) {
              this.replace({
                ...game,
                board_locked: true,
                unit: saved.unit ?? game.unit,
                direction: saved.direction ?? game.direction,
              });
            }
          }
          if (error === 'unauthorized') {
            this.session.set(null);
            this.jams.set([]);
            this.games.set([]);
            section = 'load';
          }
          this.notice.set({ section, error });
        },
      });
  }
}
