import { DOCUMENT } from '@angular/common';
import { Component, DestroyRef, HostListener, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { LanguageService } from './language';

// Read before first paint in index.html. Django admin uses its own 'theme' key.
const themeKey = 'score-theme';

@Component({
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App {
  protected readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly dark = signal(false);
  private readonly document = inject(DOCUMENT);
  private readonly root = this.document.documentElement;
  private readonly system = window.matchMedia('(prefers-color-scheme: dark)');

  constructor() {
    const refresh = () => this.updateTheme(this.root.dataset['theme']);
    refresh();
    this.system.addEventListener('change', refresh);
    inject(DestroyRef).onDestroy(() => this.system.removeEventListener('change', refresh));
  }

  protected toggleTheme(): void {
    const choice = this.dark() ? 'light' : 'dark';
    this.updateTheme(choice);
    try {
      localStorage.setItem(themeKey, choice);
    } catch {
      // Keep the selection for this page when storage is disabled.
    }
  }

  @HostListener('window:storage', ['$event'])
  protected syncTheme(event: StorageEvent): void {
    if (event.key === themeKey || event.key === null) this.updateTheme(event.newValue);
  }

  private updateTheme(choice?: string | null): void {
    if (choice === 'dark' || choice === 'light') {
      this.root.dataset['theme'] = choice;
      this.dark.set(choice === 'dark');
    } else {
      delete this.root.dataset['theme'];
      this.dark.set(this.system.matches);
    }
    const themeColor = this.document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
    if (themeColor) themeColor.content = getComputedStyle(this.root).backgroundColor;
  }
}
