import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { appConfig } from '../app.config';
import { LanguageService } from '../language';
import { OwnerGame } from '../models';
import { Dashboard } from './dashboard';
import { DashboardStore } from './store';

const jam = { id: 2, name: 'Spring' };
const owner = { name: 'Robin', staff: false };
const session = { user: owner, login_available: true, api_base_url: 'https://api.example.org/v1' };
const game: OwnerGame = {
  id: 8,
  jam,
  title: 'Race',
  unit: 'points',
  direction: 'higher',
  board_locked: false,
  keys: [{ environment: 'production', prefix: 'prefix', active: true }],
  achievements: [{ identifier: 'reach_5', name: 'High five', description: '' }],
};
const url = '/api/dashboard/games/8';

describe('owner dashboard', () => {
  let http: HttpTestingController;
  let component: ComponentFixture<Dashboard>;
  let store: DashboardStore;
  let page: HTMLElement;

  beforeEach(() => {
    document.cookie = 'csrftoken=test-token; Path=/';
    TestBed.configureTestingModule({
      providers: [...appConfig.providers, provideHttpClientTesting()],
    });
    TestBed.inject(LanguageService).set('en');
    http = TestBed.inject(HttpTestingController);
    component = TestBed.createComponent(Dashboard);
    store = component.debugElement.injector.get(DashboardStore);
    page = component.nativeElement;
    component.detectChanges();
  });
  afterEach(() => {
    document.cookie = 'csrftoken=; Path=/; Max-Age=0';
    http.verify();
  });

  async function signIn(games: OwnerGame[] = [game]) {
    http.expectOne({ method: 'GET', url: '/api/session' }).flush(session);
    http.expectOne('/api/jams').flush({
      jams: [
        { ...jam, registration: games.some((g) => g.jam.id === jam.id) ? 'owned' : 'open' },
        { id: 5, name: 'Autumn', registration: 'open' },
        { id: 6, name: 'Summer', registration: 'unavailable' },
      ],
    });
    http.expectOne('/api/dashboard').flush({ games });
    await component.whenStable();
  }

  it('only loads session data for visitors and handles disabled login', async () => {
    http.expectOne('/api/session').flush({ ...session, user: null, login_available: false });
    await component.whenStable();
    expect(page.textContent).toContain('Sign-in is currently unavailable.');
    expect(page.querySelector('a[href="/auth/login"]')).toBeNull();
    expect(page.textContent).not.toContain('prefix');
  });

  it('lists jams explicitly when the owner has no games', async () => {
    await signIn([]);
    expect(page.querySelector('h1')?.textContent).toContain('Choose a jam');
    expect(page.querySelector('select')).toBeNull();
    expect(page.querySelector('a[href="/dashboard/jams/2"]')?.textContent).toContain('Spring');
    expect(page.querySelector('a[href="/dashboard/jams/5"]')?.textContent).toContain('Autumn');
    expect(page.querySelector('a[href="/admin/"]')).toBeNull();
    expect(page.querySelector('a[href="/dashboard/jams/6"]')).toBeNull();
    expect(page.textContent).toContain('Registration unavailable');
    store.register('No implicit jam');
    http.expectNone('/api/dashboard/games');
  });

  it('distinguishes identical long titles and never picks a game arbitrarily', async () => {
    const title = 'A'.repeat(120);
    const autumn = { id: 5, name: 'Autumn' };
    await signIn([
      { ...game, title },
      { ...game, title, id: 12, jam: autumn },
    ]);
    expect(page.querySelector('h1')?.textContent).toContain('Your games');
    expect(page.querySelector('a[href="/dashboard/jams/2"]')?.textContent).toContain(jam.name);
    expect(page.querySelector('a[href="/dashboard/jams/5"]')?.textContent).toContain(autumn.name);
    expect(page.querySelector('app-settings')).toBeNull();
  });

  it('keeps saved controls in sync with the server across later achievement writes', async () => {
    await signIn();
    const title = page.querySelector<HTMLInputElement>('[name=title]')!;
    const unit = page.querySelector<HTMLSelectElement>('[name=unit]')!;
    const direction = page.querySelector<HTMLSelectElement>('[name=direction]')!;
    expect(direction.selectedOptions[0]?.textContent).toBe('Higher is better');
    title.value = ' Time trial ';
    title.dispatchEvent(new Event('input'));
    unit.value = 'time_ms';
    unit.dispatchEvent(new Event('change'));
    await component.whenStable();
    expect(direction.value).toBe('lower');
    expect(direction.selectedOptions[0]?.textContent).toBe('Lower is better');
    page.querySelector<HTMLButtonElement>('app-settings form button')!.click();
    const request = http.expectOne(url + '/settings');
    const settings = { title: 'Time trial', unit: 'time_ms', direction: 'lower' };
    expect(request.request.body).toEqual(settings);
    request.flush({ ...game, ...settings });
    await component.whenStable();
    expect(unit.value).toBe('time_ms');
    expect(direction.value).toBe('lower');
    expect(title.value).toBe('Time trial');

    const badge = { identifier: 'win', name: 'First win', description: '' };
    store.change('achievements', { ...badge, create: true });
    http.expectOne(url + '/achievements').flush({ ...game, ...settings, achievements: [badge] });
    await component.whenStable();
    expect(page.textContent).toContain('First win');
    expect(unit.value).toBe('time_ms');
    expect(direction.value).toBe('lower');
  });

  it('disables unit and ranking changes and translates server validation codes', async () => {
    await signIn([{ ...game, board_locked: true }]);
    expect(page.querySelector<HTMLSelectElement>('[name=unit]')?.disabled).toBe(true);
    expect(page.querySelector<HTMLSelectElement>('[name=direction]')?.disabled).toBe(true);
    const help = page.querySelector<HTMLDetailsElement>('app-settings details')!;
    expect(help.open).toBe(false);
    help.querySelector('summary')!.click();
    expect(help.textContent).toContain('Only admins can reset production scores.');
    store.change('achievements', {
      identifier: 'reach_5',
      name: 'Duplicate',
      description: '',
      create: true,
    });
    http
      .expectOne(url + '/achievements')
      .flush(
        { error: { code: 'duplicate_achievement', message: 'Do not display server text' } },
        { status: 400, statusText: 'Invalid' },
      );
    TestBed.inject(LanguageService).set('de');
    await component.whenStable();
    expect(page.textContent).toContain('Diese Kennung');
    expect(page.textContent).not.toContain('Do not display server text');
  });

  it('opens the achievement editor on demand, preserves a failed draft and restores focus', async () => {
    await signIn();
    const add = page.querySelector<HTMLButtonElement>('[aria-controls="achievement-editor"]')!;
    const editor = page.querySelector<HTMLElement>('#achievement-editor')!;
    expect(editor.querySelector('form')).toBeNull();
    add.click();
    await component.whenStable();
    const id = editor.querySelector<HTMLInputElement>('[name=identifier]')!;
    const name = editor.querySelector<HTMLInputElement>('[name=name]')!;
    expect(add.getAttribute('aria-expanded')).toBe('true');
    expect(document.activeElement).toBe(id);
    const save = editor.querySelector<HTMLButtonElement>('.primary')!;
    expect(save.textContent?.trim()).toBe('Save achievement');
    id.value = 'not valid';
    id.dispatchEvent(new Event('input'));
    await component.whenStable();
    save.click();
    await component.whenStable();
    expect(id.getAttribute('aria-invalid')).toBe('true');
    expect(editor.querySelector('#id-help[role=alert]')?.textContent).toContain('1–64');
    http.expectNone(url + '/achievements');
    id.value = 'reach_5';
    id.dispatchEvent(new Event('input'));
    name.value = 'Another badge';
    name.dispatchEvent(new Event('input'));
    await component.whenStable();
    expect(id.getAttribute('aria-invalid')).toBeNull();
    save.click();
    http
      .expectOne(url + '/achievements')
      .flush(
        { error: { code: 'duplicate_achievement' } },
        { status: 400, statusText: 'Duplicate' },
      );
    await component.whenStable();
    expect(page.querySelector('[role=alert]')?.textContent).toContain('already in use');
    expect(name.value).toBe('Another badge');
    id.value = 'reach_10';
    id.dispatchEvent(new Event('input'));
    await component.whenStable();
    save.click();
    const request = http.expectOne(url + '/achievements');
    const badge = { identifier: 'reach_10', name: 'Another badge', description: '' };
    expect(request.request.body).toEqual({ ...badge, create: true });
    request.flush({ ...game, achievements: [...game.achievements, badge] });
    await component.whenStable();
    expect(page.querySelector('[role=status]')?.textContent).toContain('Changes saved');
    expect(editor.querySelector('form')).toBeNull();
    expect(document.activeElement).toBe(add);
    expect(page.textContent).toContain('Another badge');
  });

  it('keeps existing achievement identifiers fixed and discards cancelled edits', async () => {
    await signIn();
    const edit = page.querySelector<HTMLButtonElement>('[aria-label="Edit · High five"]')!;
    edit.click();
    await component.whenStable();
    const editor = page.querySelector<HTMLElement>('#achievement-editor')!;
    expect(editor.querySelector<HTMLInputElement>('[name=identifier]')?.readOnly).toBe(true);
    const name = editor.querySelector<HTMLInputElement>('[name=name]')!;
    expect(document.activeElement).toBe(name);
    name.value = 'Draft';
    name.dispatchEvent(new Event('input'));
    await component.whenStable();
    editor.querySelector<HTMLButtonElement>('button[type=button]')!.click();
    await component.whenStable();
    expect(document.activeElement).toBe(edit);
    expect(page.querySelector('li h3')?.textContent).toBe('High five');
    expect(editor.querySelector('form')).toBeNull();
    http.expectNone(url + '/achievements');
  });

  it('reveals a new key only in the dialog and keeps only metadata in state', async () => {
    await signIn();
    page.querySelector<HTMLButtonElement>('[aria-label="Create key · Development"]')!.click();
    const req = http.expectOne(url + '/keys');
    expect(req.request.body).toEqual({ environment: 'development', action: 'create' });
    req.flush({
      game: { ...game, keys: [{ environment: 'development', prefix: 'short', active: true }] },
      key: 'single-display-value',
    });
    await component.whenStable();
    const dialog = document.querySelector<HTMLElement>('[role=dialog]')!;
    expect(dialog.textContent).toContain('single-display-value');
    expect(JSON.stringify(store.owned())).not.toContain('single-display-value');
    dialog.querySelector<HTMLButtonElement>('[mat-dialog-close]')!.click();
    await expect.poll(() => dialog.isConnected).toBe(false);
    expect(document.body.textContent).not.toContain('single-display-value');
    expect(page.textContent).toContain('short');
  });

  it('does not retry a stale create as a replacement', async () => {
    await signIn();
    page.querySelector<HTMLButtonElement>('[aria-label="Create key · Development"]')!.click();
    const req = http.expectOne(url + '/keys');
    expect(req.request.body.action).toBe('create');
    req.flush({ error: { code: 'key_exists' } }, { status: 400, statusText: 'Bad request' });
    await component.whenStable();
    expect(page.querySelector('[role=alert]')?.textContent).toContain('A key already exists');
    expect(document.querySelector('[role=dialog]')).toBeNull();
    http.expectNone(url + '/keys');
  });

  it.each([
    ['Replace key', 'rotate'],
    ['Revoke key', 'revoke'],
  ])('keeps %s confirmation separate from test resets', async (label, action) => {
    await signIn();
    const trigger = page.querySelector<HTMLButtonElement>(`[aria-label="${label} · Production"]`)!;
    const open = async () => {
      trigger.click();
      await component.whenStable();
      return document.querySelector<HTMLElement>('[role=dialog]')!;
    };
    const cancelled = await open();
    expect(cancelled.textContent).toContain('Race · Spring · Production');
    expect(cancelled.querySelector('[name=scope]')).toBeNull();
    cancelled.querySelector<HTMLButtonElement>('[mat-dialog-close]')!.click();
    await expect.poll(() => cancelled.isConnected).toBe(false);
    http.expectNone(url + '/keys');

    const confirmed = await open();
    confirmed.querySelector<HTMLButtonElement>('.primary')!.click();
    await expect.poll(() => confirmed.isConnected).toBe(false);
    const request = http.expectOne({ method: 'POST', url: url + '/keys' });
    expect(request.request.body).toEqual({ environment: 'production', action });
    request.flush({ game, key: action === 'rotate' ? 'new-key' : null });
    await component.whenStable();
    if (action === 'rotate') {
      const reveal = document.querySelector<HTMLElement>('[role=dialog]')!;
      expect(reveal.querySelector('code')?.textContent).toBe('new-key');
      reveal.querySelector<HTMLButtonElement>('[mat-dialog-close]')!.click();
      await expect.poll(() => reveal.isConnected).toBe(false);
    } else {
      expect(page.textContent).toContain('Key revoked.');
    }
    http.expectNone(url + '/reset');
  });

  it('offers reset beside Development only and forgets a cancelled full reset', async () => {
    await signIn();
    const dev = page.querySelector('app-access .key:first-child')!;
    const production = page.querySelector('app-access .key:last-child')!;
    expect(dev.textContent).toContain('Development');
    expect(dev.textContent).toContain('No active key');
    expect(production.textContent).toContain('Production');
    expect(production.textContent).not.toContain('Reset');
    expect(page.querySelector('input[name=scope]')).toBeNull();
    const reset = dev.querySelector<HTMLButtonElement>('[aria-haspopup=dialog]')!;
    expect(reset.textContent?.trim()).toBe('Reset test results');
    reset.click();
    await component.whenStable();
    const prompt = document.querySelector<HTMLElement>('[role=dialog]')!;
    expect(prompt.getAttribute('aria-describedby')).toBe('action-target');
    expect(prompt.querySelector('#action-target')?.textContent).toBe('Race · Spring');
    expect(prompt.querySelector('p, [role=status]')).toBeNull();
    expect([...prompt.querySelectorAll('label')].map((label) => label.textContent?.trim())).toEqual(
      ['High scores only', 'All test results'],
    );
    prompt.querySelector<HTMLInputElement>('[value=full]')!.click();
    await component.whenStable();
    expect(prompt.querySelector('[role=status]')?.textContent).toContain(
      'progress, unlocks and participation',
    );
    prompt.querySelector<HTMLInputElement>('[value=highscore]')!.click();
    await component.whenStable();
    expect(prompt.querySelector('[role=status]')).toBeNull();
    prompt.querySelector<HTMLInputElement>('[value=full]')!.click();
    await component.whenStable();
    prompt.querySelector<HTMLButtonElement>('[mat-dialog-close]')!.click();
    await expect.poll(() => prompt.isConnected).toBe(false);
    http.expectNone(url + '/reset');
    reset.click();
    await component.whenStable();
    const next = document.querySelector<HTMLElement>('[role=dialog]')!;
    expect(next.querySelector<HTMLInputElement>('input:checked')?.value).toBe('highscore');
    next.querySelector<HTMLButtonElement>('[mat-dialog-close]')!.click();
    await expect.poll(() => document.querySelector('[role=dialog]')).toBeNull();
    http.expectNone(url + '/reset');
  });

  it.each(['highscore', 'full'])('confirms a %s reset once for development', async (scope) => {
    await signIn([
      { ...game, keys: [{ environment: 'development', prefix: 'dev', active: true }] },
    ]);
    const reset = page.querySelector<HTMLButtonElement>('app-access [aria-haspopup=dialog]')!;
    reset.click();
    await component.whenStable();
    const prompt = document.querySelector<HTMLElement>('[role=dialog]')!;
    if (scope === 'full') prompt.querySelector<HTMLInputElement>('[value=full]')!.click();
    await component.whenStable();
    http.expectNone(url + '/reset');
    prompt.querySelector<HTMLButtonElement>('.primary')!.click();
    await expect.poll(() => prompt.isConnected).toBe(false);
    const req = http.expectOne({ method: 'POST', url: url + '/reset' });
    expect(req.request.body).toEqual({ environment: 'development', scope });
    await component.whenStable();
    expect(reset.getAttribute('aria-disabled')).toBe('true');
    reset.click();
    await component.whenStable();
    expect(document.querySelector('[role=dialog]')).toBeNull();
    req.flush(game);
    await component.whenStable();
    expect(reset.getAttribute('aria-disabled')).toBe('false');
    expect(reset.closest('li')?.querySelector('[role=status]')?.textContent).toContain(
      'Test results reset.',
    );
  });

  it('pairs each engine and language with its download and key location', async () => {
    await signIn();
    const integration = page.querySelector<HTMLElement>('app-integration')!;
    expect(integration.querySelector('select')).toBeNull();
    expect(integration.querySelector('a[href^="/docs/api"]')?.textContent).toContain(
      'API documentation',
    );
    expect(page.textContent).not.toContain(session.api_base_url);
    expect(page.querySelector('h1')?.textContent?.trim()).toBe('Race');
    const select = async (choice: string) => {
      integration.querySelector<HTMLInputElement>(`input[value="${choice}"]`)!.click();
      await component.whenStable();
    };
    const download = (target: string, file: string, hint: string) => {
      const link = integration.querySelector('a[download]')!;
      expect(link.getAttribute('href')).toBe(url + '/clients/' + target);
      expect(link.getAttribute('download')).toBe(file);
      expect(integration.querySelector('a[href^="/docs/api"]')?.getAttribute('href')).toBe(
        '/docs/api?client=' + target,
      );
      expect(integration.querySelector('.instructions')?.textContent).toContain(hint);
    };
    download('godot-gdscript', 'Score.gd', 'Score.gd');
    expect(integration.textContent).toContain('res://score.key');
    expect(integration.querySelector('dl')!.textContent).toContain('Supported');
    expect(integration.querySelector('details')!.open).toBe(false);
    await select('godot-csharp');
    download('godot-csharp', 'Score.cs', 'Godot .NET');
    expect(integration.querySelector('dl')!.textContent).toContain(
      'Unavailable in Godot 4 with C#',
    );
    expect(integration.textContent).toContain('non-resource');
    await select('unity');
    expect(integration.querySelector('[name=godot]')).toBeNull();
    download('unity-csharp', 'Score.cs', 'Assets/Resources/score-key.txt');
    expect(integration.textContent).toContain('SCORE_API_KEY');
    await select('unreal');
    download('unreal-cpp', 'JamScore.h', 'Content/Score/score.key');
    expect(integration.querySelector('dl')!.textContent).toContain('Not supported by this client');
    expect(integration.textContent).toContain('UE 5.4+ · C++');
    expect(integration.textContent).not.toContain('Assets/Resources');
    expect(integration.querySelector('details')!.textContent).toContain(
      'Additional Non-Asset Directories to Package',
    );
    expect(integration.querySelector('details')!.textContent).toContain('SCORE_API_KEY');
    await select('python');
    download('python', 'score.py', 'SCORE_API_KEY');
    expect(integration.querySelector('details')).toBeNull();
    expect(integration.querySelector('dl')!.textContent).toContain('Not supported');
    expect(integration.textContent).not.toContain('score-key.txt');
    await select('godot');
    TestBed.inject(LanguageService).set('de');
    await component.whenStable();
    download('godot-csharp', 'Score.cs', 'Godot-.NET');
    expect(integration.textContent).toContain('Web-Export');
    expect(integration.textContent).toContain('API-Dokumentation');
    await select('unreal');
    download('unreal-cpp', 'JamScore.h', 'neben der .cpp-Datei');
    expect(integration.textContent).toContain('Vom Client nicht unterstützt');
    expect(integration.textContent).toContain('SCORE_API_KEY Vorrang');
  });

  it('clears private data if the session expires mid-edit', async () => {
    await signIn();
    store.change('settings', { ...game, title: 'Not saved' });
    http.expectOne(url + '/settings').flush({}, { status: 401, statusText: 'Expired' });
    await component.whenStable();
    expect(store.owned()).toEqual([]);
    expect(page.textContent).toContain('session expired');
    expect(page.textContent).not.toContain('prefix');
  });
});

describe('jam-specific registration', () => {
  let http: HttpTestingController;
  let harness: RouterTestingHarness;
  const autumn = { id: 5, name: 'Autumn' };
  const page = () => harness.routeNativeElement!;

  beforeEach(async () => {
    document.cookie = 'csrftoken=test-token; Path=/';
    TestBed.configureTestingModule({
      providers: [...appConfig.providers, provideHttpClientTesting()],
    });
    TestBed.inject(LanguageService).set('en');
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
  });
  afterEach(() => {
    document.cookie = 'csrftoken=; Path=/; Max-Age=0';
    http.verify();
  });

  async function visit(path: string, games: OwnerGame[] | null) {
    await harness.navigateByUrl('/dashboard/jams/' + path);
    await loadDashboard(games);
  }

  async function loadDashboard(games: OwnerGame[] | null) {
    http.expectOne('/api/session').flush({ ...session, user: games ? owner : null });
    http.expectOne('/api/jams').flush({
      jams: [
        ...[jam, autumn].map((j) => ({
          ...j,
          registration: games?.some((g) => g.jam.id === j.id) ? 'owned' : 'open',
        })),
        { id: 6, name: 'Summer', registration: 'unavailable' },
      ],
    });
    if (games) http.expectOne('/api/dashboard').flush({ games });
    else http.expectNone('/api/dashboard');
    harness.detectChanges();
    await harness.fixture.whenStable();
  }

  it('keeps the jam on a sign-in retry without sending a callback or picking a dropdown', async () => {
    await visit('5?error=login_cancelled', null);
    expect(page().querySelector('h1')?.textContent).toContain('Register a game for Autumn');
    expect(page().querySelector('a[href="/auth/login?jam=5"]')?.textContent).toContain(
      'Sign in with itch.io',
    );
    expect(page().querySelector('[role=alert]')?.textContent).toContain('Sign-in cancelled');
    expect(page().querySelector('a[href="/jams/5"]')).not.toBeNull();
    expect(page().querySelector('select')).toBeNull();
  });

  it('registers only in the named jam and switches directly to the new game', async () => {
    await visit('5', [game]);
    expect(page().querySelector('h1')?.textContent).toContain('Autumn');
    expect(page().querySelector('select')).toBeNull();
    const title = page().querySelector<HTMLInputElement>('input[name=title]')!;
    title.value = ' Snow ';
    title.dispatchEvent(new Event('input'));
    await harness.fixture.whenStable();
    const register = page().querySelector<HTMLButtonElement>('form button')!;
    register.click();
    register.click();
    const req = http.expectOne({ method: 'POST', url: '/api/dashboard/games' });
    expect(req.request.headers.get('X-CSRFToken')).toBe('test-token');
    expect(req.request.body).toEqual({ jam_id: 5, title: 'Snow' });
    req.flush({ ...game, id: 12, jam: autumn, title: 'Snow', keys: [] });
    await harness.fixture.whenStable();
    expect(page().querySelector('h1')?.textContent?.trim()).toBe('Snow');
    expect(page().querySelector('a[href="/games/12"]')).not.toBeNull();
    expect(page().textContent).not.toContain('prefix');
    expect(page().textContent).not.toContain('Dashboard');
  });

  it('resolves an existing game for that jam even when it is not first', async () => {
    await visit('5', [game, { ...game, id: 12, jam: autumn }]);
    expect(page().querySelector('a[href="/games/12"]')).not.toBeNull();
    expect(page().querySelector('a[href="/jams/5"]')?.textContent).toContain('Autumn');
    expect(page().querySelector('a[href="/dashboard"]')?.textContent).toContain('Switch game');
    expect(page().querySelector('.register')).toBeNull();
    http.expectNone('/api/dashboard/games');
  });

  it('returns from Unreal examples to the selected jam and header download', async () => {
    const games = [game, { ...game, id: 12, jam: autumn }];
    await visit('5', games);
    page().querySelector<HTMLInputElement>('input[value="unreal"]')!.click();
    await harness.fixture.whenStable();
    page().querySelector<HTMLAnchorElement>('app-integration a[href^="/docs/api"]')!.click();
    // The guide's httpResource keeps the fixture unstable until we answer /api/session.
    await expect
      .poll(() => page().querySelector('.source pre')?.textContent)
      .toContain('FJamScore::Progress');
    http.expectOne('/api/session').flush(session);
    await harness.fixture.whenStable();
    const back = page().querySelector<HTMLAnchorElement>('#api-topics .back')!;
    expect(back.getAttribute('href')).toBe('/dashboard/jams/5');
    back.click();
    await harness.fixture.whenStable();
    await loadDashboard(games);
    expect(page().querySelector<HTMLInputElement>('input[value="unreal"]')!.checked).toBe(true);
    expect(page().querySelector('a[download]')?.getAttribute('href')).toBe(
      '/api/dashboard/games/12/clients/unreal-cpp',
    );
  });

  it('keeps a submitted registration in its jam and drops the draft after leaving', async () => {
    await visit('5', []);
    const title = page().querySelector<HTMLInputElement>('input[name=title]')!;
    title.value = 'Do not reuse';
    title.dispatchEvent(new Event('input'));
    await harness.fixture.whenStable();
    page().querySelector<HTMLButtonElement>('form button')!.click();
    const registration = http.expectOne('/api/dashboard/games');
    await harness.fixture.whenStable();
    expect(page().querySelector('form a')?.hasAttribute('href')).toBe(false);
    expect(await TestBed.inject(Router).navigateByUrl('/dashboard/jams/2')).toBe(false);
    expect(registration.cancelled).toBe(false);
    registration.flush(
      { error: { code: 'invalid_input' } },
      { status: 400, statusText: 'Invalid' },
    );
    await harness.fixture.whenStable();
    expect(page().querySelector('form a')?.getAttribute('href')).toBe('/jams/5');
    await visit('2', []);
    expect(page().querySelector<HTMLInputElement>('input[name=title]')?.value).toBe('');
    expect(page().querySelector('h1')?.textContent).toContain('Spring');
  });

  it('keeps a key response on screen when navigating away during issuance', async () => {
    const router = TestBed.inject(Router);
    await visit('2', [game]);
    page().querySelector<HTMLButtonElement>('[aria-label="Create key · Development"]')!.click();
    const request = http.expectOne(url + '/keys');
    expect(await router.navigateByUrl('/docs/api')).toBe(false);
    expect(await router.navigateByUrl('/dashboard')).toBe(false);
    expect(await router.navigateByUrl('/dashboard/jams/5')).toBe(false);
    const unloading = () => window.dispatchEvent(new Event('beforeunload', { cancelable: true }));
    expect(unloading()).toBe(false);
    expect(request.cancelled).toBe(false);
    request.flush({ game, key: 'one-time-key' });
    await harness.fixture.whenStable();
    const dialog = document.querySelector<HTMLElement>('[role=dialog]')!;
    expect(dialog.querySelector('code')?.textContent).toBe('one-time-key');
    dialog.querySelector<HTMLButtonElement>('[mat-dialog-close]')!.click();
    await expect.poll(() => dialog.isConnected).toBe(false);
    expect(unloading()).toBe(true);
    await visit('5', [game]);
    expect(page().textContent).not.toContain('one-time-key');
  });

  it('allows leaving while the dashboard is only reading', async () => {
    await harness.navigateByUrl('/dashboard/jams/2');
    const read = http.expectOne('/api/session');
    await visit('5', []);
    expect(read.cancelled).toBe(true);
  });

  it.each(['/dashboard/jams/42;jam=5', '/dashboard;jam=5'])(
    'rejects a jam override in %s',
    async (path) => {
      await harness.navigateByUrl(path);
      expect(page().querySelector('h1')?.textContent).toContain('unavailable');
      http.expectNone('/api/session');
    },
  );

  it.each(['42', '05', '0', 'invalid', '6'])(
    'never falls back to another jam for %s',
    async (path) => {
      await visit(path, [game]);
      expect(page().querySelector('h1')?.textContent).toContain('unavailable');
      expect(page().querySelector('form')).toBeNull();
      expect(page().textContent).not.toContain('Race');
    },
  );
});
