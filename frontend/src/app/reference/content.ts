import type { Client } from '../client-setup';

const en = {
  title: 'Game API',
  base: 'Base URL',
  unavailable: 'Couldn’t load the base URL.',
  contents: 'Contents',
  setup: 'Setup',
  basics: 'HTTP requests',
  start: 'Send a test score',
  downloads: 'Downloads and keys',
  language: 'Code examples',
  install: {
    'godot-gdscript': 'In Godot 4, add `Score.gd` as an autoload named `Score`.',
    'godot-csharp': 'Add `Score.cs` to your Godot 4 .NET project.',
    'unity-csharp': 'In Unity 6, put `Score.cs` in `Assets/`.',
    'unreal-cpp':
      'In an Unreal Engine 5.4+ C++ project, put `JamScore.h` beside the `.cpp` file of an actor in your level.',
    python: 'Put `score.py` beside your main script. Use Python 3.10 or later.',
  },
  saveKey: (file: string) => `Paste the development key into \`${file}\`.`,
  env: 'Set the environment variable `SCORE_API_KEY` to your development key.',
  unrealModules:
    'In your module’s `.Build.cs` file, add `"HTTP"` and `"Json"` to `PrivateDependencyModuleNames`.',
  unrealInclude: 'Add `#include "JamScore.h"` above the methods in the actor’s `.cpp` file.',
  shell: 'Run `read -rs SCORE_API_KEY` in Bash. Paste your development key and press Enter.',
  run: {
    'godot-gdscript': 'Attach `ScoreTest.gd` to a node and run the scene.',
    'godot-csharp': 'Attach `ScoreTest.cs` to a node and run the scene.',
    'unity-csharp': 'Attach `ScoreTest.cs` to a GameObject and press Play.',
    'unreal-cpp':
      'Paste the example after `Super::BeginPlay()` in `BeginPlay()`. Rebuild and press Play.',
    python:
      'Save the example beside `score.py` and run `python test_score.py`. Use `asyncio.run()` only for this terminal demo. In a game loop it can freeze play for 10 seconds or more during an outage.',
  },
  output: 'Output for a new player',
  pythonWeb: 'This Python client doesn’t run in a browser.',
  godotWeb: 'Godot 4 can’t export C# games to the web.',
  unrealWeb: 'This client supports desktop builds. It doesn’t run in a browser.',
  copy: 'Copy code',
  copied: 'Copied',
  manual: 'Select the code to copy it manually.',
  endpoints: 'Endpoints',
  auth: 'Authentication',
  key: 'The key identifies your game. Use a development key to test it and a production key for public results.',
  header: 'Send the key in the `X-API-Key` header. Omit cookies.',
  json: 'For POST requests, use `Content-Type: application/json`. Extra fields and repeated query parameters are rejected.',
  names: 'Player names',
  name: 'Use 3–32 letters (A–Z, a–z) or digits. In one jam, `Alex` and `ALEX` share results. Test scores stay separate.',
  request: 'Request body',
  response: 'Response',
  units: 'High score units',
  direction:
    'Choose a unit and ranking before the first high score. A test score also locks these settings.',
  percentage:
    'For 75%, send `75` to `/progress` or `7500` to `/highscore` with the percentage unit.',
  unit: 'Unit',
  send: 'Send',
  display: 'Displayed',
  ranking: 'Default ranking',
  range: 'Use whole numbers from −9,007,199,254,740,991 to 9,007,199,254,740,991.',
  errors: 'Limits and errors',
  quota:
    'Each game allows 600 requests per 60 seconds in development and another 600 in production. The first request starts the window. Replacing the key doesn’t reset it. Browser preflights don’t count. The maximum JSON body size is 4 KiB.',
  handling: (field: string) => `Check \`${field}\` in your game. The message can change.`,
};

const de: typeof en = {
  title: 'Spiel-API',
  base: 'Basis-URL',
  unavailable: 'Die Basis-URL konnte nicht geladen werden.',
  contents: 'Inhalt',
  setup: 'Einrichtung',
  basics: 'HTTP-Anfragen',
  start: 'Testwert senden',
  downloads: 'Downloads und Schlüssel',
  language: 'Codebeispiele',
  install: {
    'godot-gdscript': 'Richte `Score.gd` in Godot 4 als Autoload namens `Score` ein.',
    'godot-csharp': 'Füge `Score.cs` in Godot 4 zu deinem .NET-Projekt hinzu.',
    'unity-csharp': 'Lege `Score.cs` in Unity 6 unter `Assets/` ab.',
    'unreal-cpp':
      'Lege `JamScore.h` in deinem C++-Projekt für Unreal Engine ab Version 5.4 neben die `.cpp`-Datei eines Actors aus deinem Level.',
    python: 'Lege `score.py` neben das Startskript. Verwende Python ab Version 3.10.',
  },
  saveKey: (file: string) => `Speichere den Entwicklungsschlüssel in \`${file}\`.`,
  env: 'Setze die Umgebungsvariable `SCORE_API_KEY` auf deinen Entwicklungsschlüssel.',
  unrealModules:
    'Ergänze in der `.Build.cs`-Datei deines Moduls die Liste `PrivateDependencyModuleNames` um `"HTTP"` und `"Json"`.',
  unrealInclude:
    'Füge in der `.cpp`-Datei des Actors vor den Methoden `#include "JamScore.h"` ein.',
  shell:
    'Gib in Bash `read -rs SCORE_API_KEY` ein. Füge den Entwicklungsschlüssel ein und drücke die Eingabetaste.',
  run: {
    'godot-gdscript': 'Hänge `ScoreTest.gd` an einen Node und starte die Szene.',
    'godot-csharp': 'Hänge `ScoreTest.cs` an einen Node und starte die Szene.',
    'unity-csharp': 'Füge `ScoreTest.cs` einem GameObject hinzu und drücke Play.',
    'unreal-cpp':
      'Füge das Beispiel in `BeginPlay()` direkt nach `Super::BeginPlay()` ein. Kompiliere das Projekt neu und klicke auf Play.',
    python:
      'Speichere das Beispiel neben `score.py` und starte es mit `python test_score.py`. Verwende `asyncio.run()` nur für diesen Test im Terminal. Bei einem Ausfall kann es die Spielschleife für 10 Sekunden oder länger blockieren.',
  },
  output: 'Ausgabe bei einem neuen Namen',
  pythonWeb: 'Dieser Python-Client läuft nicht im Browser.',
  godotWeb: 'Godot 4 unterstützt keinen Web-Export mit C#.',
  unrealWeb: 'Dieser Client unterstützt Desktop-Builds. Er läuft nicht im Browser.',
  copy: 'Code kopieren',
  copied: 'Kopiert',
  manual: 'Markiere den Code und kopiere ihn von Hand.',
  endpoints: 'Endpunkte',
  auth: 'Authentifizierung',
  key: 'Der Schlüssel bestimmt das Spiel. Verwende den Entwicklungsschlüssel zum Testen und den Produktionsschlüssel für öffentliche Ergebnisse.',
  header: 'Sende den Schlüssel im Header `X-API-Key`. Lass Cookies weg.',
  json: 'Verwende für POST-Anfragen `Content-Type: application/json`. Zusätzliche Felder und doppelte Parameter führen zu einem Fehler.',
  names: 'Spielernamen',
  name: 'Namen bestehen aus 3–32 Buchstaben (A–Z, a–z) oder Ziffern. `Alex` und `ALEX` teilen sich die Ergebnisse im selben Jam. Testergebnisse bleiben getrennt.',
  request: 'Anfragedaten',
  response: 'Antwort',
  units: 'Einheiten für Rekorde',
  direction:
    'Wähle vor dem ersten Rekord Einheit und Rangfolge. Auch ein Testrekord sperrt diese Einstellungen.',
  percentage:
    'Für 75 % Fortschritt sende `75` an `/progress`. Für einen Rekord in der Einheit Prozent sende `7500` an `/highscore`.',
  unit: 'Einheit',
  send: 'Wert',
  display: 'Anzeige',
  ranking: 'Vorgabe',
  range: 'Verwende ganze Zahlen von −9.007.199.254.740.991 bis 9.007.199.254.740.991.',
  errors: 'Limits und Fehler',
  quota:
    'Pro Spiel sind in Entwicklung und Produktion jeweils 600 Anfragen in 60 Sekunden erlaubt. Die erste Anfrage startet das Zeitfenster. Ein Schlüsselwechsel setzt es nicht zurück. Preflight-Anfragen zählen nicht mit. Die JSON-Daten dürfen höchstens 4 KiB groß sein.',
  handling: (field: string) =>
    `Werte im Spiel \`${field}\` aus. Der Wortlaut der Meldung kann sich ändern.`,
};

export const copy = { en, de };

export const endpoints = [
  {
    id: 'player',
    method: 'GET',
    path: '/v1/player',
    input: '?name=Alex',
    en: {
      label: 'Look up a player',
      help: 'Check a name without recording a visit. Here, ALEX has played another game in the jam. Both flags are false for a new name.',
      tip: 'If a new player picks a name with `played_this_game: true`, offer to check another name.',
    },
    de: {
      label: 'Spielernamen prüfen',
      help: 'Die Abfrage speichert nichts. ALEX hat bisher nur ein anderes Spiel im Jam gespielt. Bei einem neuen Namen sind beide Werte `false`.',
      tip: 'Steht bei einem neuen Spieler `played_this_game: true`, biete einen anderen Namen an.',
    },
    response: {
      name: 'ALEX',
      exists_in_jam: true,
      played_this_game: false,
      progress: null,
      highscore: null,
    },
  },
  {
    id: 'confirm',
    method: 'POST',
    path: '/v1/player/confirm',
    input: { name: 'Alex' },
    en: {
      label: 'Confirm a player',
      help: 'Record a visit before the player scores. You can skip this call if you count players from their first result.',
      tip: 'Confirming again returns the current scores. Until the first personal best, `highscore` is `null`.',
    },
    de: {
      label: 'Teilnahme bestätigen',
      help: 'Bestätige die Teilnahme schon bei der Namenswahl. Ohne diesen Aufruf zählt ein Spieler ab dem ersten Ergebnis.',
      tip: 'Eine erneute Bestätigung gibt die aktuellen Ergebnisse zurück. Ohne Rekord steht in `highscore` der Wert `null`.',
    },
    response: {
      name: 'ALEX',
      exists_in_jam: true,
      played_this_game: true,
      progress: 0,
      highscore: null,
    },
  },
  {
    id: 'progress',
    method: 'POST',
    path: '/v1/progress',
    input: { name: 'Alex', progress: 75 },
    en: {
      label: 'Save progress',
      help: 'Send a whole percentage from 0 to 100. Going from 60% to 75% adds 15 points to the player’s jam total.',
      tip: 'If you send `60` after `75`, the server returns `updated: false` and keeps `75`.',
    },
    de: {
      label: 'Fortschritt speichern',
      help: 'Sende den Fortschritt als ganze Zahl von 0 bis 100. Der Sprung von 60 % auf 75 % bringt 15 Punkte für den Jam.',
      tip: 'Sendest du nach `75` den Wert `60`, meldet der Server `updated: false`. Der Fortschritt bleibt bei `75`.',
    },
    response: { updated: true, progress: 75 },
  },
  {
    id: 'highscore',
    method: 'POST',
    path: '/v1/highscore',
    input: { name: 'Alex', value: 83456 },
    en: {
      label: 'Submit a high score',
      help: 'Choose the unit and ranking in the dashboard before your first high score. For a race, select “Time (ms)” and “Lower is better”. Send `83456` for 1:23.456.',
      tip: 'The response always includes the personal best. If a faster time was already saved, you get that time and `updated: false`.',
    },
    de: {
      label: 'Rekord einreichen',
      help: 'Wähle vor dem ersten Rekord Einheit und Rangfolge im Dashboard. Für ein Rennen mit „Zeit (ms)“ und „Niedriger ist besser“ sendest du für 1:23,456 den Wert `83456`.',
      tip: 'Die Antwort enthält den persönlichen Rekord. War die bisherige Zeit schneller, erhältst du diese Zeit und `updated: false`.',
    },
    response: { updated: true, highscore: 83456 },
  },
  {
    id: 'achievement',
    method: 'POST',
    path: '/v1/achievement',
    input: { name: 'Alex', achievement: 'first_win' },
    en: {
      label: 'Unlock an achievement',
      help: 'Create “First win” in the dashboard with the ID `first_win`. IDs are case-sensitive. Each game can have up to 5 achievements, including hidden ones.',
      tip: 'A second unlock returns `unlocked: true` and `updated: false`.',
    },
    de: {
      label: 'Erfolg freischalten',
      help: 'Lege im Dashboard den Erfolg „Erster Sieg“ mit der Kennung `first_win` an. Achte auf Groß- und Kleinschreibung. Pro Spiel sind bis zu 5 Erfolge möglich. Ausgeblendete Erfolge zählen mit.',
      tip: 'Beim zweiten Freischalten erhältst du `unlocked: true` und `updated: false`.',
    },
    response: { updated: true, achievement: 'first_win', unlocked: true },
  },
  {
    id: 'achievements',
    method: 'GET',
    path: '/v1/achievements',
    input: '',
    en: {
      label: 'List achievements',
      help: 'Lists every achievement in the game, including those nobody has earned.',
      tip: 'Use `achievement` to unlock an item. IDs can contain 1–64 letters (A–Z, a–z), digits, underscores or hyphens.',
    },
    de: {
      label: 'Erfolge auflisten',
      help: 'Die Liste enthält alle Erfolge im Spiel, auch die noch nicht freigeschalteten.',
      tip: 'Verwende zum Freischalten die Kennung aus `achievement`. Erlaubt sind 1–64 Buchstaben (A–Z, a–z), Ziffern, Unterstriche oder Bindestriche.',
    },
    response: {
      achievements: [{ achievement: 'first_win', name: 'First win', description: 'Win a round.' }],
    },
  },
  {
    id: 'leaderboard',
    method: 'GET',
    path: '/v1/leaderboard',
    input: '?limit=25&offset=0',
    en: {
      label: 'Get the leaderboard',
      help: 'Returns one personal best per player. With `direction: lower`, the smallest value ranks first. Ties share a rank and appear in name order.',
      tip: 'By default you get 25 entries starting at offset 0. For the next page use `offset=25`. Choose a `limit` from 1 to 100. The ranks and `total` cover the whole leaderboard.',
    },
    de: {
      label: 'Bestenliste abrufen',
      help: 'Jeder Spieler erscheint einmal mit seinem Rekord. Bei `direction: lower` steht der kleinste Wert oben. Gleichstände teilen sich einen Rang und sind nach Namen sortiert.',
      tip: 'Standardmäßig erhältst du 25 Einträge ab Position 0. Mit `offset=25` folgt die nächste Seite. Für `limit` sind 1 bis 100 erlaubt. Die Ränge und `total` beziehen sich auf die gesamte Liste.',
    },
    response: {
      unit: 'time_ms',
      direction: 'lower',
      total: 2,
      entries: [
        { rank: 1, name: 'ALEX', value: 83456 },
        { rank: 2, name: 'SAM', value: 91200 },
      ],
    },
  },
] as const;

export const errorFields = {
  'godot-gdscript': { code: 'result.error.code', delay: 'result.error.retry_after' },
  'godot-csharp': { code: 'error.Code', delay: 'error.RetryAfter' },
  'unity-csharp': { code: 'result.error.code', delay: 'result.retryAfter' },
  'unreal-cpp': { code: 'Result.ErrorCode', delay: 'Result.RetryAfter' },
  python: { code: 'error.code', delay: 'error.retry_after' },
} satisfies Record<Client, { code: string; delay: string }>;

export function errorsFor(client?: Client) {
  const delay = client && errorFields[client].delay;
  const file = client && client !== 'python';
  return [
    {
      code: '400 invalid_input',
      en: 'Check the field names, value types and achievement ID. Remove extra fields and duplicate parameters.',
      de: 'Prüfe Feldnamen, Datentypen und Erfolgskennung. Entferne zusätzliche Felder und doppelte Parameter.',
    },
    {
      code: '401 invalid_key',
      en: file
        ? 'Check the game key. If it works in the editor, check the exported key file.'
        : 'Check the game key in `SCORE_API_KEY`.',
      de: file
        ? 'Prüfe den Spielschlüssel. Funktioniert er im Editor, prüfe die Schlüsseldatei im Export.'
        : 'Prüfe den Spielschlüssel in `SCORE_API_KEY`.',
    },
    {
      code: '403 name_unavailable',
      en: 'Ask the player to choose another name.',
      de: 'Bitte den Spieler, einen anderen Namen zu wählen.',
    },
    {
      code: '403 player_limit',
      en: 'This game has reached 1,000 players in this environment. Existing players can continue.',
      de: 'Das Spiel hat in dieser Umgebung 1.000 Spieler erreicht. Bisherige Spieler können weiterspielen.',
    },
    {
      code: '404 not_found',
      en: 'Check the API host and the path, including `/v1`.',
      de: 'Prüfe die API-Domain und den Pfad einschließlich `/v1`.',
    },
    {
      code: '405 method_not_allowed',
      en: 'Check whether the endpoint expects GET or POST.',
      de: 'Prüfe, ob der Endpunkt GET oder POST erwartet.',
    },
    {
      code: '413 body_too_large',
      en: 'Reduce the JSON body to 4 KiB or less.',
      de: 'Kürze die JSON-Daten auf höchstens 4 KiB.',
    },
    {
      code: '429 rate_limited',
      en: delay
        ? `Wait the number of seconds in \`${delay}\` before sending another request.`
        : 'Use `curl -i` to see the `Retry-After` header. Wait that many seconds.',
      de: delay
        ? `Die Wartezeit in Sekunden steht in \`${delay}\`.`
        : 'Mit `curl -i` siehst du den Header `Retry-After`. Warte die angegebene Anzahl Sekunden.',
    },
    {
      code: '500 internal_error',
      en: client
        ? 'The client already retried once. Let the player continue offline.'
        : 'Retry once. If that fails, let the player continue offline.',
      de: client
        ? 'Der Client hat es bereits ein zweites Mal versucht. Lass den Spieler offline weiterspielen.'
        : 'Versuche es einmal erneut. Schlägt auch das fehl, lass den Spieler offline weiterspielen.',
    },
  ];
}
