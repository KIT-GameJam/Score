import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { Subject } from 'rxjs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { routes } from '../app.routes';
import { LanguageService } from '../language';
import { NotFound } from './status';

const jam = { id: 8, name: 'Spring Jam', total: 0 };
const game = { id: 3, title: 'Racer', unit: 'time_ms', direction: 'lower' };
const badge = { identifier: 'winner', name: 'Road star', description: 'Win the race.' };
const standings = [
  { rank: 1, name: 'DASH', total: 150 },
  { rank: 2, name: 'ALEX', total: 90 },
  { rank: 2, name: 'BEN', total: 90 },
  { rank: 4, name: 'KIM', total: 20 },
];

describe('public pages', () => {
  let http: HttpTestingController;
  let harness: RouterTestingHarness;
  let language: LanguageService;
  let visible: DocumentVisibilityState;
  function page(): HTMLElement {
    return harness.routeNativeElement!;
  }
  function next(path: string, value: object, delay = 0): void {
    vi.advanceTimersByTime(delay);
    http.expectOne({ method: 'GET', url: path }).flush(value);
    harness.detectChanges();
  }

  beforeEach(async () => {
    visible = 'visible';
    vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => visible);
    vi.spyOn(Math, 'random').mockReturnValue(0);
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] });
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter(routes)],
    });
    http = TestBed.inject(HttpTestingController);
    language = TestBed.inject(LanguageService);
    language.set('en');
    harness = await RouterTestingHarness.create();
  });
  afterEach(() => {
    http.verify();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('lists jam and player counts once per column with a link for each jam', async () => {
    await harness.navigateByUrl('/');
    next('/api/jams', { jams: [{ ...jam, game_count: 7, player_count: 14 }] });
    const table = page().querySelector('table[aria-label="Game jams"]')!;
    expect([...table.querySelectorAll('thead th')].map((el) => el.textContent?.trim())).toEqual([
      'Jam',
      'Games',
      'Players',
    ]);
    expect(table.querySelector('tbody a')?.getAttribute('href')).toBe('/jams/8');
    expect(page().querySelector('a[href^="/dashboard"]')).toBeNull();
    expect(page().textContent).not.toContain('How scores work');
    expect([...table.querySelectorAll('td')].map((el) => el.textContent?.trim())).toEqual([
      '7',
      '14',
    ]);
    expect(page().querySelector('[role=status]')?.textContent?.trim()).toBe('');
  });

  it('keeps the registration or management link tied to the visible jam', async () => {
    await harness.navigateByUrl('/jams/8');
    next('/api/jams/8', { ...jam, games: [], standings: [], registration: 'open' });
    const action = () => page().querySelector('a[href="/dashboard/jams/8"]')!;
    expect(action().textContent?.trim()).toBe('Register a game');
    expect(page().querySelector('details')?.open).toBe(false);
    next('/api/jams/8', { ...jam, games: [], standings: [], registration: 'owned' }, 3000);
    expect(action().textContent?.trim()).toBe('Manage game');
    language.set('de');
    harness.detectChanges();
    expect(action().textContent?.trim()).toBe('Spiel verwalten');
    next('/api/jams/8', { ...jam, games: [], standings: [], registration: 'unavailable' }, 3000);
    expect(page().querySelector('a[href^="/dashboard"]')).toBeNull();
    expect(page().textContent).toContain('Anmeldung nicht verfügbar');
    await harness.navigateByUrl('/jams/9');
    expect(page().querySelector('a[href="/dashboard/jams/8"]')).toBeNull();
    next('/api/jams/9', { ...jam, id: 9, games: [], standings: [], registration: 'open' });
    expect(page().querySelector('a[href="/dashboard/jams/9"]')?.textContent?.trim()).toBe(
      'Spiel anmelden',
    );
  });

  it('preserves tied ranks and a name filter across failed and successful updates', async () => {
    await harness.navigateByUrl('/jams/8');
    const data = { ...jam, games: [{ ...game, player_count: 4 }], standings, total: 4 };
    next('/api/jams/8', data);
    expect(
      [...page().querySelectorAll('app-board tbody tr')].map((row) =>
        row.firstChild?.textContent?.trim(),
      ),
    ).toEqual(['1', '2', '2', '4']);
    expect(page().querySelector('table[aria-label="Games"] a')?.getAttribute('href')).toBe(
      '/games/3',
    );
    const search = page().querySelector('input')!;
    search.focus();
    search.value = 'alex';
    search.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/jams/8?q=alex');
    expect(document.activeElement).toBe(search);
    next('/api/jams/8?q=alex', { ...data, total: 1, standings: [standings[1]] });
    harness.detectChanges();
    expect(page().querySelectorAll('app-board tbody tr')).toHaveLength(1);
    expect(page().querySelector('[data-rank]')?.textContent?.trim()).toBe('2');
    expect(document.activeElement).toBe(search);
    expect(page().querySelector('app-board tbody a')?.getAttribute('href')).toBe(
      '/jams/8/players/ALEX',
    );
    vi.advanceTimersByTime(3000);
    http.expectOne('/api/jams/8?q=alex').flush({}, { status: 503, statusText: 'Unavailable' });
    harness.detectChanges();
    expect(page().textContent).toContain('Updates delayed');
    expect(page().textContent).toContain('ALEX');
    next(
      '/api/jams/8?q=alex',
      { ...data, total: 1, standings: [{ rank: 1, name: 'ALEX', total: 200 }] },
      3000,
    );
    expect(page().querySelector('[role=status]')?.textContent?.trim()).toBe('');
    expect(page().textContent).toContain('200');
    expect(page().querySelector('input')?.value).toBe('alex');
  });

  it('keeps focus on the same player when a live update moves a row', async () => {
    await harness.navigateByUrl('/jams/8');
    const data = { ...jam, games: [], total: 4, standings };
    next('/api/jams/8', data);
    const kim = page().querySelector<HTMLAnchorElement>('a[href$="/KIM"]')!;
    kim.focus();
    next(
      '/api/jams/8',
      { ...data, standings: [{ name: 'KIM', rank: 1, total: 180 }, ...standings.slice(0, 3)] },
      3000,
    );
    expect(page().querySelector('tbody a')).toBe(kim);
    expect(document.activeElement).toBe(kim);
  });

  it('pages a jam by URL, retains ranks and restarts a debounced search on page one', async () => {
    await harness.navigateByUrl('/jams/8');
    next('/api/jams/8', { ...jam, total: 101, games: [], standings });
    const link = page().querySelector<HTMLAnchorElement>('app-board a[rel=next]')!;
    expect(link.getAttribute('href')).toBe('/jams/8?page=2');
    expect(page().querySelector('#board-title')?.textContent).toContain('(101)');
    link.click();
    await harness.fixture.whenStable();
    expect(document.activeElement).toBe(page().querySelector('#board-title'));
    expect(page().textContent).not.toContain('DASH');
    const data = {
      ...jam,
      total: 101,
      games: [],
      standings: [{ name: 'SAM', rank: 100, total: 0 }],
    };
    next('/api/jams/8?page=2', data);
    expect(page().querySelector('[data-rank]')?.textContent?.trim()).toBe('100');
    expect(page().querySelector('a[rel=next]')).toBeNull();
    expect(page().querySelector('a[rel=prev]')?.getAttribute('href')).toBe('/jams/8?page=1');
    expect(page().textContent).toContain('Page 2 of 2');
    const search = page().querySelector('input')!;
    search.focus();
    search.value = 'sa';
    search.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(100);
    search.value = 'sad';
    search.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    await harness.fixture.whenStable();
    next('/api/jams/8?q=sad', { ...data, total: 0, standings: [] });
    expect(document.activeElement).toBe(search);
    expect(page().textContent).toContain('No matching names');
    expect(page().textContent).not.toContain('SAM');
    search.value = '';
    search.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    await harness.fixture.whenStable();
    next('/api/jams/8', { ...data, standings });
    expect(page().textContent).toContain('DASH');
  });

  it('discards an unsubmitted search when paging before the debounce', async () => {
    await harness.navigateByUrl('/jams/8?q=A');
    const data = { ...jam, games: [], total: 115, standings };
    next('/api/jams/8?q=A', data);
    const search = page().querySelector('input')!;
    search.value = 'ALEX';
    search.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(125);
    page().querySelector<HTMLAnchorElement>('a[rel=next]')!.click();
    await harness.fixture.whenStable();
    next('/api/jams/8?page=2&q=A', { ...data, standings: [{ name: 'ADA', rank: 109, total: 1 }] });
    vi.advanceTimersByTime(300);
    await harness.fixture.whenStable();
    expect(search.value).toBe('A');
    expect(page().querySelector('tbody a')?.textContent).toBe('ADA');
    expect(TestBed.inject(Router).url).toBe('/jams/8?page=2&q=A');
    http.expectNone('/api/jams/8?q=ALEX');
  });

  it('does not let a debounced search cancel navigation while the dashboard loads', async () => {
    const router = TestBed.inject(Router);
    const chunk = new Subject<typeof NotFound>();
    const loadComponent = vi.fn(() => chunk);
    router.resetConfig(
      router.config.map((route) =>
        route.path === 'dashboard/jams/:jam' ? { ...route, loadComponent } : route,
      ),
    );
    await harness.navigateByUrl('/jams/8');
    next('/api/jams/8', { ...jam, games: [], total: 4, standings });
    const search = page().querySelector('input')!;
    search.value = 'ALEX';
    search.dispatchEvent(new Event('input'));
    const leaving = router.navigateByUrl('/dashboard/jams/8');
    await expect.poll(() => loadComponent.mock.calls.length).toBe(1);
    vi.advanceTimersByTime(250);
    chunk.next(NotFound);
    chunk.complete();
    expect(await leaving).toBe(true);
    expect(router.url).toBe('/dashboard/jams/8');
    http.expectNone('/api/jams/8?q=ALEX');
  });

  it('keeps the query and global rank across game pages and handles removed pages', async () => {
    language.set('de');
    await harness.navigateByUrl('/games/3?q=A&page=2');
    const data = {
      ...game,
      jam,
      total: 300,
      achievements: [],
      entries: [{ rank: 265, name: 'ADA', value: 150 }],
    };
    next('/api/games/3?page=2&q=A', data);
    expect(page().querySelector('[data-rank]')?.textContent?.trim()).toBe('265');
    expect(page().querySelector('a[rel=next]')?.getAttribute('href')).toBe('/games/3?page=3&q=A');
    expect(page().querySelector('input')?.value).toBe('A');
    expect(page().textContent).toContain('Seite 2 von 3');
    next('/api/games/3?page=2&q=A', { ...data, total: 70, entries: [] }, 3000);
    expect(page().textContent).toContain('Erste Seite');
    expect(page().querySelector('app-board a')?.getAttribute('href')).toBe('/games/3?q=A');
    expect(page().querySelector('input')?.value).toBe('A');
  });

  it('pauses while hidden, then immediately refreshes and drops removed data', async () => {
    await harness.navigateByUrl('/jams/8');
    next('/api/jams/8', { ...jam, total: 4, games: [], standings });
    visible = 'hidden';
    document.dispatchEvent(new Event('visibilitychange'));
    vi.advanceTimersByTime(9000);
    http.expectNone('/api/jams/8');
    visible = 'visible';
    document.dispatchEvent(new Event('visibilitychange'));
    vi.advanceTimersByTime(0);
    http.expectOne('/api/jams/8').flush({}, { status: 404, statusText: 'Gone' });
    harness.detectChanges();
    expect(page().textContent).not.toContain('ALEX');
    expect(page().textContent).toContain('unavailable');
  });

  it('loads immediately, spreads the first refresh and then polls every three seconds', async () => {
    vi.mocked(Math.random).mockReturnValue(0.5);
    await harness.navigateByUrl('/jams/8');
    const data = { ...jam, total: 4, games: [], standings };
    next('/api/jams/8', data);
    vi.advanceTimersByTime(3749);
    http.expectNone('/api/jams/8');
    next('/api/jams/8', data, 1);
    vi.advanceTimersByTime(2999);
    http.expectNone('/api/jams/8');
    next('/api/jams/8', data, 1);
  });

  it('clears results on navigation to the same name in another jam', async () => {
    await harness.navigateByUrl('/jams/8/players/alEx');
    next('/api/jams/8/players/ALEX', {
      jam,
      name: 'ALEX',
      total: 0,
      games: [
        {
          ...game,
          progress: 0,
          highscore: null,
          achievements: [badge],
        },
      ],
    });
    expect(page().textContent).toContain('Road star');
    expect(page().textContent).toContain('No score');
    expect(page().textContent).toContain('Everyone playing as ALEX shares these results.');
    await harness.navigateByUrl('/jams/9/players/ALEX');
    expect(page().textContent).not.toContain('Road star');
    next('/api/jams/9/players/ALEX', {
      jam: { id: 9, name: 'Winter' },
      name: 'ALEX',
      total: 75,
      games: [
        {
          ...game,
          progress: 75,
          highscore: 0,
          achievements: [],
        },
      ],
    });
    expect(page().textContent).toContain('00:00.000');
    expect(page().textContent).toContain('75%');
  });

  it('changes language in place, preserving titles and localizing units and rarity', async () => {
    await harness.navigateByUrl('/games/3');
    next('/api/games/3', {
      ...game,
      jam,
      total: 1,
      entries: [{ name: 'ALEX', rank: 1, value: 83456 }],
      achievements: [{ ...badge, unlocks: 1, players: 4, rarity: 25 }],
    });
    expect(page().textContent).toContain('01:23.456');
    expect(page().textContent).toContain('Time · Lower is better');
    expect(page().textContent).not.toContain('Time (ms)');
    expect(page().querySelector('app-board tbody a')?.getAttribute('href')).toBe(
      '/jams/8/players/ALEX',
    );
    language.set('de');
    harness.detectChanges();
    expect(document.documentElement.lang).toBe('de');
    expect(page().textContent).toContain('Racer');
    expect(page().textContent).toContain('ALEX');
    expect(page().textContent).toContain('Road star');
    expect(page().textContent).toContain('01:23,456');
    expect(page().textContent).toContain('Niedriger ist besser');
    expect(page().textContent).toContain('25\u00a0%');
  });

  it('shows localized empty states without assuming a sample jam exists', async () => {
    language.set('de');
    await harness.navigateByUrl('/');
    next('/api/jams', { jams: [] });
    expect(page().textContent).toContain('Noch keine Jams');
    await harness.navigateByUrl('/jams/8');
    next('/api/jams/8', { ...jam, games: [], standings: [] });
    expect(page().textContent).toContain('Noch keine Spiele');
    expect(page().textContent).toContain('Noch keine Spieler');
  });

  it('rejects malformed route parameters locally', async () => {
    await harness.navigateByUrl('/jams/not-an-id/players/AL%20EX');
    vi.advanceTimersByTime(0);
    expect(page().textContent).toContain('unavailable');
  });
});
