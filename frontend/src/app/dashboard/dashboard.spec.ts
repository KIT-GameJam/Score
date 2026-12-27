import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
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
    http.expectOne('/api/jams').flush({ jams: [jam, { id: 5, name: 'Autumn' }] });
    http.expectOne('/api/dashboard').flush({ games });
    await component.whenStable();
  }

  it('only loads session data for visitors and handles disabled login', async () => {
    http.expectOne('/api/session').flush({ ...session, user: null, login_available: false });
    await component.whenStable();
    expect(page.textContent).toContain('isn’t configured');
    expect(page.querySelector('a[href="/auth/login"]')).toBeNull();
    expect(page.textContent).not.toContain('prefix');
  });

  it('offers the remaining jam and sends one CSRF-protected registration', async () => {
    await signIn();
    expect(store.available().map((jam) => jam.id)).toEqual([5]);
    expect(page.querySelector('a[href="/admin/"]')).toBeNull();
    store.select(null);
    store.register(5, 'Snow');
    store.register(5, 'Snow');
    const req = http.expectOne({ method: 'POST', url: '/api/dashboard/games' });
    expect(req.request.headers.get('X-CSRFToken')).toBe('test-token');
    expect(req.request.body).toEqual({ jam_id: 5, title: 'Snow' });
    req.flush({ ...game, id: 12, jam: { id: 5, name: 'Autumn' }, title: 'Snow', keys: [] });
    await component.whenStable();
    expect(store.available()).toEqual([]);
    expect(store.current()?.id).toBe(12);
    expect(page.textContent).not.toContain('prefix');
  });

  it('keeps saved controls in sync with the server across later achievement writes', async () => {
    await signIn();
    const title = page.querySelector<HTMLInputElement>('[name=title]')!;
    const unit = page.querySelector<HTMLSelectElement>('[name=unit]')!;
    const direction = page.querySelector<HTMLSelectElement>('[name=direction]')!;
    title.value = ' Time trial ';
    title.dispatchEvent(new Event('input'));
    unit.value = 'time_ms';
    unit.dispatchEvent(new Event('change'));
    await component.whenStable();
    expect(direction.value).toBe('lower');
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

  it('reveals a new key only in the dialog and keeps only metadata in state', async () => {
    await signIn();
    page.querySelector<HTMLButtonElement>('[aria-label="Create key · Development"]')!.click();
    const req = http.expectOne(url + '/keys');
    expect(req.request.body).toEqual({ environment: 'development', action: 'rotate' });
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

  it('asks before resetting and always limits resets to development', async () => {
    await signIn();
    const reset = page.querySelector<HTMLButtonElement>('app-access section:last-child button')!;
    reset.click();
    await component.whenStable();
    const prompt = document.querySelector<HTMLElement>('[role=dialog]')!;
    expect(prompt.textContent).toContain('Race · Spring · Development');
    expect(prompt.textContent).toContain('high scores only');
    prompt.querySelector<HTMLButtonElement>('[mat-dialog-close]')!.click();
    await expect.poll(() => prompt.isConnected).toBe(false);
    http.expectNone(url + '/reset');
    page.querySelector<HTMLInputElement>('[value=full]')!.click();
    reset.click();
    await component.whenStable();
    document.querySelector<HTMLButtonElement>('[role=dialog] .primary')!.click();
    await expect.poll(() => document.querySelector('[role=dialog]')).toBeNull();
    const req = http.expectOne(url + '/reset');
    expect(req.request.body).toEqual({ environment: 'development', scope: 'full' });
    req.flush(game);
  });

  it('changes the authenticated client URL for every engine target', async () => {
    await signIn();
    const select = page.querySelector<HTMLSelectElement>('app-access select')!;
    for (const id of ['python', 'unity-csharp', 'godot-csharp', 'godot-gdscript']) {
      select.value = id;
      select.dispatchEvent(new Event('change'));
      await component.whenStable();
      expect(page.querySelector('a[download]')?.getAttribute('href')).toBe(url + '/clients/' + id);
    }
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
