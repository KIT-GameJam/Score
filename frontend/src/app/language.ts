import { DOCUMENT } from '@angular/common';
import { computed, effect, inject, Injectable, signal } from '@angular/core';
import { copy } from './copy';
import { integer, Language, percentage, score } from './format';
import { Unit } from './models';

function preferredLanguage(): Language {
  try {
    const saved = localStorage.getItem('language');
    if (saved === 'en' || saved === 'de') return saved;
  } catch {
    // Cookies and storage can be disabled. Switching languages still works in memory.
  }
  return navigator.language.startsWith('de') ? 'de' : 'en';
}

@Injectable({ providedIn: 'root' })
export class LanguageService {
  private readonly document = inject(DOCUMENT);
  readonly language = signal(preferredLanguage());
  readonly t = computed(() => copy[this.language()]);

  constructor() {
    effect(() => (this.document.documentElement.lang = this.language()));
  }

  set(language: Language): void {
    this.language.set(language);
    try {
      localStorage.setItem('language', language);
    } catch {
      // Storage is optional.
    }
  }

  number(value: number): string {
    return integer(value, this.language());
  }

  percent(value: number): string {
    return percentage(value, this.language());
  }

  score(value: number, unit: Unit): string {
    return score(value, unit, this.language());
  }
}
