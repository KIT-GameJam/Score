import { afterNextRender, Component, inject, Type } from '@angular/core';
import { LanguageService } from './language';

const retryKey = 'score-bundle-retry';

// Only retry a missing route bundle. Keep application errors visible to Angular.
export async function lazyPage<T>(load: Promise<Type<T>>) {
  const page = await load.catch((error: unknown) => {
    if (
      error instanceof TypeError &&
      /failed to fetch dynamically imported module|error loading dynamically imported module|importing a module script failed/i.test(
        error.message,
      )
    ) {
      return MissingPage;
    }
    throw error;
  });
  if (page !== MissingPage) {
    try {
      sessionStorage.removeItem(retryKey);
    } catch {
      // Storage is optional.
    }
  }
  return page;
}

@Component({
  template: `
    <div id="page-load-error" class="stack" role="alert">
      <h1>{{ t().loadFailed }}</h1>
      <div>
        <button class="button" type="button" (click)="reload()">{{ t().retry }}</button>
      </div>
    </div>
  `,
})
class MissingPage {
  protected readonly t = inject(LanguageService).t;

  constructor() {
    // This runs only once navigation has passed the dashboard guards and the
    // browser URL points to the requested page. A deployed build may have
    // removed a chunk from the previous version while this tab was open.
    afterNextRender(() => {
      if (!navigator.onLine) return;
      try {
        if (sessionStorage.getItem(retryKey)) return;
        sessionStorage.setItem(retryKey, '1');
      } catch {
        // Without a reliable loop guard, leave the retry to the visitor.
        return;
      }
      this.reload();
    });
  }

  protected reload(): void {
    window.location.reload();
  }

  // This component can occupy the guarded dashboard route.
  canLeave(): boolean {
    return true;
  }
}
