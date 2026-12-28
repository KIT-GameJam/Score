import { Component, computed, input } from '@angular/core';

export const clients = {
  'godot-gdscript': {
    label: 'Godot GDScript',
    file: 'Score.gd',
    example: 'ScoreTest.gd',
    key: 'res://score.key',
    packaging: 'godotExport',
  },
  'godot-csharp': {
    label: 'Godot C#',
    file: 'Score.cs',
    example: 'ScoreTest.cs',
    key: 'res://score.key',
    packaging: 'godotExport',
  },
  'unity-csharp': {
    label: 'Unity C#',
    file: 'Score.cs',
    example: 'Assets/ScoreTest.cs',
    key: 'Assets/Resources/score-key.txt',
    packaging: 'unityExport',
  },
  'unreal-cpp': {
    label: 'Unreal C++',
    file: 'JamScore.h',
    example: 'BeginPlay()',
    key: 'Content/Score/score.key',
    packaging: 'unrealExport',
  },
  python: { label: 'Python', file: 'score.py', example: 'test_score.py', key: 'SCORE_API_KEY' },
} as const;
export type Client = keyof typeof clients;

export function usesLocalApi(base?: string): boolean {
  if (!base) return false;
  try {
    const host = new URL(base).hostname;
    return host === 'localhost' || host.endsWith('.localhost') || host === '127.0.0.1';
  } catch {
    return false;
  }
}

const en = {
  keyFile: 'Key file',
  variable: 'Key variable',
  web: 'Web export',
  supported: 'Supported',
  script: 'Script',
  builds: 'Export settings',
  override: 'The editor and desktop builds check `SCORE_API_KEY` first.',
  godotExport: 'In Export → Resources, add `score.key` to the filter for non-resource files.',
  unityExport: 'Web builds use the key file. Rebuild the game after changing it.',
  unrealExport:
    'Under Project Settings → Packaging → Additional Non-Asset Directories to Package, add `Score` (relative to `Content`).',
  local: 'This file uses localhost. For release, download it from the public jam site.',
  'godot-gdscript': { location: '`Score.gd` as `Score`', browser: '' },
  'godot-csharp': {
    location: '`Score.cs` in your Godot .NET project',
    browser: 'Unavailable in Godot 4 with C#',
  },
  'unity-csharp': { location: '`Assets/Score.cs`', browser: '' },
  'unreal-cpp': {
    location: '`JamScore.h` beside your actor’s `.cpp` file',
    browser: 'Not supported by this client',
  },
  python: {
    location: '`score.py` beside your main script',
    browser: 'Not supported by this client',
  },
};

const de: typeof en = {
  keyFile: 'Schlüsseldatei',
  variable: 'Variable',
  web: 'Web-Export',
  supported: 'Unterstützt',
  script: 'Skript',
  builds: 'Exporteinstellungen',
  override: 'Im Editor und auf dem Desktop hat `SCORE_API_KEY` Vorrang vor der Schlüsseldatei.',
  godotExport:
    'Trage `score.key` unter Export → Ressourcen in den Filter für Nicht-Ressourcen ein.',
  unityExport:
    'Im Browser liest das Spiel die Schlüsseldatei. Erstelle das Spiel nach einem Schlüsselwechsel neu.',
  unrealExport:
    'Trage unter Project Settings → Packaging → Additional Non-Asset Directories to Package den Ordner `Score` ein (relativ zu `Content`).',
  local:
    'Diese Datei nutzt localhost. Lade sie vor der Veröffentlichung von der öffentlichen Jam-Seite herunter.',
  'godot-gdscript': { location: '`Score.gd` als `Score`', browser: '' },
  'godot-csharp': {
    location: '`Score.cs` im Godot-.NET-Projekt',
    browser: 'In Godot 4 mit C# nicht verfügbar',
  },
  'unity-csharp': { location: '`Assets/Score.cs`', browser: '' },
  'unreal-cpp': {
    location: '`JamScore.h` neben der `.cpp`-Datei deines Actors',
    browser: 'Vom Client nicht unterstützt',
  },
  python: {
    location: '`score.py` neben dem Startskript',
    browser: 'Vom Client nicht unterstützt',
  },
};
export const setupCopy = { en, de };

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
