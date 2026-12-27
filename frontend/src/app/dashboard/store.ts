import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { computed, DestroyRef, inject, Injectable, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize, forkJoin, map, Observable, of, switchMap } from 'rxjs';
import { copy, ErrorCode } from '../copy';
import {
  Achievement,
  Environment,
  GameSettings,
  JamList,
  JamPreview,
  OwnerGame,
  Session,
} from '../models';

interface ChangeBody {
  settings: Omit<GameSettings, 'id'>;
  achievements: Achievement & { create: boolean };
  reset: { environment: 'development'; scope: 'full' | 'highscore' };
}

type Section = 'load' | 'register' | 'keys' | 'logout' | keyof ChangeBody;
type Message = 'saved' | 'created' | 'revoked' | 'resetDone';

interface Notice {
  section: Section;
  error?: ErrorCode;
  message?: Message;
}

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
  private readonly jams = signal<JamPreview[]>([]);
  readonly session = signal<Session | null>(null);
  readonly selected = signal<number | null>(null);
  readonly busy = signal(false);
  readonly notice = signal<Notice | null>(null);

  readonly owned = this.games.asReadonly();
  readonly current = computed(() => this.games().find((game) => game.id === this.selected()));
  readonly available = computed(() => {
    const registered = new Set(this.games().map((game) => game.jam.id));
    return this.jams().filter((jam) => !registered.has(jam.id));
  });

  select(id: number | null): void {
    this.notice.set(null);
    this.selected.set(id);
  }

  load(): void {
    const data = this.http.get<Session>('/api/session').pipe(
      switchMap((session) => {
        if (!session.user) return of({ session, jams: [], games: [] });
        return forkJoin({
          jams: this.http.get<JamList>('/api/jams'),
          dashboard: this.http.get<{ games: OwnerGame[] }>('/api/dashboard'),
        }).pipe(map(({ jams, dashboard }) => ({ session, ...jams, ...dashboard })));
      }),
    );
    this.run('load', data, ({ session, jams, games }) => {
      this.session.set(session);
      this.jams.set(jams);
      this.games.set(games);
      this.selected.set(games[0]?.id ?? null);
    });
  }

  logout(): void {
    this.run('logout', this.http.post('/api/logout', {}), () => {
      this.session.update((session) => session && { ...session, user: null });
      this.games.set([]);
      this.jams.set([]);
      this.select(null);
    });
  }

  register(jam_id: number, title: string): void {
    const request = this.http.post<OwnerGame>('/api/dashboard/games', { jam_id, title });
    this.run('register', request, (game) => {
      this.games.update((games) => [...games, game]);
      this.select(game.id);
      this.notice.set({ section: 'settings', message: 'created' });
    });
  }

  change<S extends keyof ChangeBody>(
    section: S,
    body: ChangeBody[S],
    done?: (game: OwnerGame) => void,
  ): void {
    const url = '/api/dashboard/games/' + this.selected() + '/' + section;
    this.run(section, this.http.post<OwnerGame>(url, body), (game) => {
      this.replace(game);
      done?.(game);
      this.notice.set({ section, message: section === 'reset' ? 'resetDone' : 'saved' });
    });
  }

  key(environment: Environment, action: 'rotate' | 'revoke', reveal: (key: string) => void): void {
    const url = '/api/dashboard/games/' + this.selected() + '/keys';
    const request = this.http.post<{ game: OwnerGame; key: string | null }>(url, {
      environment,
      action,
    });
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
    if (this.busy()) return;
    this.busy.set(true);
    this.notice.set(null);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.busy.set(false)),
      )
      .subscribe({
        next: onSuccess,
        error: (e: HttpErrorResponse) => {
          const error = errorCode(e);
          if (error === 'unauthorized') {
            this.session.set(null);
            this.jams.set([]);
            this.games.set([]);
            this.select(null);
            section = 'load';
          }
          this.notice.set({ section, error });
        },
      });
  }
}
