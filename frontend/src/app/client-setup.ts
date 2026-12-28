import { Component, computed, inject, input } from '@angular/core';
import { LanguageService } from './language';

export const clients = {
  'godot-gdscript': { label: 'Godot · GDScript', file: 'Score.gd', example: 'ScoreTest.gd' },
  'godot-csharp': { label: 'Godot · C#', file: 'Score.cs', example: 'ScoreTest.cs' },
  'unity-csharp': { label: 'Unity · C#', file: 'Score.cs', example: 'Assets/ScoreTest.cs' },
  python: { label: 'Python', file: 'score.py', example: 'test_score.py' },
} as const;
export type Client = keyof typeof clients;

const en = {
  gdscript: 'Add `Score.gd` as an autoload named `Score`.',
  csharp: 'Add `Score.cs` to your Godot .NET project.',
  godotKey:
    'Put the key in `res://score.key`. In the editor and on desktop, `SCORE_API_KEY` overrides this file.',
  godotExport: 'Under Export → Resources, add `score.key` to the non-resource file filter.',
  godotWeb:
    'For web and desktop exports, add `score.key` to the non-resource file filter under Export → Resources.',
  godotNoWeb: 'Godot 4 C# doesn’t support web exports.',
  unity: 'Put `Score.cs` in `Assets/`.',
  unityKey: 'Paste just the key into `Assets/Resources/score-key.txt`.',
  unityWeb:
    'Web builds read this file. In the editor and desktop builds, `SCORE_API_KEY` takes priority.',
  python: 'Put `score.py` next to your game’s main script.',
  pythonKey: 'Set the `SCORE_API_KEY` environment variable before starting Python.',
  pythonNoWeb: 'This Python client doesn’t run in a browser.',
  local:
    'This file connects to localhost. Before publishing, download it from the jam’s HTTPS site and rebuild.',
};
const de: typeof en = {
  gdscript: 'Richte `Score.gd` als Autoload mit dem Namen `Score` ein.',
  csharp: 'Füge `Score.cs` zu deinem Godot-.NET-Projekt hinzu.',
  godotKey:
    'Speichere den Schlüssel in `res://score.key`. Im Editor und auf dem Desktop hat `SCORE_API_KEY` Vorrang.',
  godotExport:
    'Trage `score.key` im Exportdialog unter Ressourcen in den Filter für Nicht-Ressourcen ein.',
  godotWeb:
    'Trage `score.key` für Web und Desktop unter Export → Ressourcen in den Filter für Nicht-Ressourcen ein.',
  godotNoWeb: 'Godot 4 unterstützt keinen Web-Export mit C#.',
  unity: 'Lege `Score.cs` in `Assets/` ab.',
  unityKey: 'Speichere nur den Schlüssel in `Assets/Resources/score-key.txt`.',
  unityWeb:
    'Im Browser liest das Spiel diese Datei. Im Editor und auf dem Desktop hat `SCORE_API_KEY` Vorrang.',
  python: 'Lege `score.py` neben das Startskript deines Spiels.',
  pythonKey: 'Setze die Umgebungsvariable `SCORE_API_KEY`, bevor du Python startest.',
  pythonNoWeb: 'Dieser Python-Client läuft nicht im Browser.',
  local:
    'Diese Datei verbindet sich mit localhost. Lade sie vor der Veröffentlichung von der HTTPS-Seite des Jams herunter und erstelle das Spiel neu.',
};

// Translations can place filenames and identifiers anywhere in a sentence.
@Component({
  selector: 'app-inline-code',
  template: `
    @for (part of parts(); track $index) {
      @if ($odd) {
        <code>{{ part }}</code>
      } @else {
        <ng-container>{{ part }}</ng-container>
      }
    }
  `,
  styles: 'code { font-size: 0.94em; background: var(--wash); padding: 0.06em 0.18em; }',
})
export class InlineCode {
  readonly text = input.required<string>();
  protected readonly parts = computed(() => this.text().split('`'));
}

@Component({
  selector: 'app-client-setup',
  imports: [InlineCode],
  template: `
    @if (note(); as note) {
      <p>{{ note }}</p>
    }
    <ol>
      @for (step of steps(); track $index) {
        <li><app-inline-code [text]="step" /></li>
      }
      @if (run(); as run) {
        <li><app-inline-code [text]="run" /></li>
      }
    </ol>
    @if (apiBase()?.startsWith('http://')) {
      <small>{{ t().local }}</small>
    }
  `,
  styles: `
    :host {
      display: block;
    }
    p {
      margin-bottom: 0.45rem;
      font-weight: 600;
    }
    ol {
      margin: 0;
      padding-left: 1.25rem;
    }
    li + li {
      margin-top: 0.35rem;
    }
    small {
      display: block;
      margin-top: 0.6rem;
    }
  `,
})
export class ClientSetup {
  readonly target = input.required<Client>();
  readonly apiBase = input<string>();
  readonly run = input<string>();
  private readonly i18n = inject(LanguageService);
  private readonly t = computed(() => (this.i18n.language() === 'de' ? de : en));
  protected readonly note = computed(() => {
    switch (this.target()) {
      case 'godot-csharp':
        return this.t().godotNoWeb;
      case 'python':
        return this.t().pythonNoWeb;
      default:
        return '';
    }
  });
  protected readonly steps = computed(() => {
    const t = this.t();
    switch (this.target()) {
      case 'godot-gdscript':
        return [t.gdscript, t.godotKey, t.godotWeb];
      case 'godot-csharp':
        return [t.csharp, t.godotKey, t.godotExport];
      case 'unity-csharp':
        return [t.unity, t.unityKey, t.unityWeb];
      case 'python':
        return [t.python, t.pythonKey];
    }
  });
}
