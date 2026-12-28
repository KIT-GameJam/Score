import type { Client } from '../client-setup';

const en = {
  title: 'Game API',
  base: 'Base URL',
  unavailable: 'Couldn’t load the base URL.',
  start: 'Send a test result',
  language: 'Code examples',
  key: (file?: string) =>
    file
      ? `Get \`${file}\` and your game’s development key from the dashboard.`
      : 'Use the development key from your game’s dashboard.',
  shell:
    'In Bash, run `read -rs SCORE_API_KEY`, paste the key and press Enter. Then run the example.',
  run: {
    'godot-gdscript': 'Attach `ScoreTest.gd` to a node and run the scene.',
    'godot-csharp': 'Save this as `ScoreTest.cs`, attach it to a node and run the scene.',
    'unity-csharp': 'Save this as `Assets/ScoreTest.cs`, attach it to a GameObject and press Play.',
    python: 'Save this as `test_score.py` next to `score.py` and run `python test_score.py`.',
  },
  result:
    'For a new name, the console prints `75`. Change `75` to `60` and run it again. The result stays at `75`.',
  shellResult: 'For a new player, look for `"progress": 75` in the JSON response.',
  copy: 'Copy code',
  copied: 'Copied',
  manual: 'Select the code to copy it manually.',
  endpoints: 'Endpoints',
  auth: 'Every request needs an `X-API-Key` header. The key identifies your game and selects development or production. Omit cookies.',
  json: 'Send POST requests with `Content-Type: application/json` and only the fields shown.',
  name: 'Use 3–32 letters (A–Z, a–z) or digits for `name`. Within one jam, `Alex` and `ALEX` share results. Test scores stay separate.',
  request: 'Request',
  response: 'Response',
  units: 'High score units',
  direction:
    'The first high score locks the unit and ranking, even with a development key. The leaderboard returns the current `direction`.',
  percentage:
    'For 75%, send `75` to `/progress` or `7500` to `/highscore` with the percentage unit.',
  unit: 'Unit',
  send: 'Send',
  display: 'Displayed',
  ranking: 'Default ranking',
  range:
    'High scores must be whole numbers between −9,007,199,254,740,991 and 9,007,199,254,740,991.',
  errors: 'Limits and errors',
  quota:
    'All players using the same key share 600 requests per 60 seconds. The first request starts the timer. Browser preflight requests are free. JSON bodies can be up to 4 KiB.',
  handling: (field: string) => `Check \`${field}\` in your game. The message can change.`,
};

const de: typeof en = {
  title: 'Spiel-API',
  base: 'Basis-URL',
  unavailable: 'Die Basis-URL konnte nicht geladen werden.',
  start: 'Ein Testergebnis senden',
  language: 'Codebeispiele',
  key: (file?: string) =>
    file
      ? `Du brauchst \`${file}\` und den Entwicklungsschlüssel aus dem Dashboard deines Spiels.`
      : 'Verwende den Entwicklungsschlüssel aus dem Dashboard deines Spiels.',
  shell:
    'Gib in Bash `read -rs SCORE_API_KEY` ein, füge den Schlüssel ein und drücke die Eingabetaste. Führe dann das Beispiel aus.',
  run: {
    'godot-gdscript': 'Hänge `ScoreTest.gd` an einen Node und starte die Szene.',
    'godot-csharp':
      'Speichere das Beispiel als `ScoreTest.cs`, hänge es an einen Node und starte die Szene.',
    'unity-csharp':
      'Speichere das Beispiel als `Assets/ScoreTest.cs`, füge es einem GameObject hinzu und drücke Play.',
    python:
      'Speichere das Beispiel als `test_score.py` neben `score.py` und starte es mit `python test_score.py`.',
  },
  result: 'Bei einem neuen Namen siehst du `75`. Sende danach `60`. Das Ergebnis bleibt `75`.',
  shellResult: 'Bei einem neuen Namen steht `"progress": 75` in der JSON-Antwort.',
  copy: 'Code kopieren',
  copied: 'Kopiert',
  manual: 'Markiere den Code und kopiere ihn von Hand.',
  endpoints: 'Endpunkte',
  auth: 'Sende bei jeder Anfrage den Spielschlüssel im Header `X-API-Key`. Er bestimmt das Spiel und ob die Ergebnisse öffentlich sind. Sende keine Cookies mit.',
  json: 'Verwende für POST-Anfragen `Content-Type: application/json` und nur die gezeigten Felder.',
  name: 'Namen bestehen aus 3–32 Buchstaben (A–Z, a–z) oder Ziffern. `Alex` und `ALEX` teilen sich die Ergebnisse im selben Jam. Testergebnisse bleiben getrennt.',
  request: 'Anfrage',
  response: 'Antwort',
  units: 'Einheiten für Rekorde',
  direction:
    'Der erste Rekord legt Einheit und Rangfolge fest, auch mit einem Entwicklungsschlüssel. Die Rangfolge steht im Feld `direction` der Bestenliste.',
  percentage:
    'Für 75 % Fortschritt sende `75` an `/progress`. Für einen Rekord in der Einheit Prozent sende `7500` an `/highscore`.',
  unit: 'Einheit',
  send: 'Wert',
  display: 'Anzeige',
  ranking: 'Vorgabe',
  range:
    'Rekorde müssen ganze Zahlen zwischen −9.007.199.254.740.991 und 9.007.199.254.740.991 sein.',
  errors: 'Limits und Fehler',
  quota:
    'Alle Spieler mit demselben Schlüssel teilen sich 600 Anfragen pro 60 Sekunden. Die erste Anfrage startet das Zeitfenster. Preflight-Anfragen zählen nicht mit. Der JSON-Inhalt darf höchstens 4 KiB groß sein.',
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
      label: 'Check a player name',
      help: 'A lookup saves nothing. In this example, ALEX has played another game in the jam. For a new name, both flags are false.',
      tip: 'If a first-time player gets `played_this_game: true`, offer a different name before saving a result.',
    },
    de: {
      label: 'Spielernamen prüfen',
      help: 'Die Abfrage speichert nichts. Hier hat ALEX bisher nur ein anderes Spiel im Jam gespielt. Bei einem neuen Namen sind beide Werte false.',
      tip: 'Wer zum ersten Mal spielt und `played_this_game: true` erhält, sollte vor dem Speichern einen anderen Namen wählen können.',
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
      label: 'Record a player without a score',
      help: 'Call this when a player accepts a name if you want to count them before they score. The first progress update, high score or achievement also records the player.',
      tip: 'Calling it again returns the current results. A missing personal best is `null`, even when progress is zero.',
    },
    de: {
      label: 'Teilnahme ohne Ergebnis speichern',
      help: 'Damit kannst du Spieler schon bei der Namenswahl erfassen. Das erste Ergebnis oder der erste freigeschaltete Erfolg erfasst sie automatisch.',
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
      label: 'Save progress for the jam',
      help: 'Send a whole percentage from 0 to 100. If a player goes from 60% to 75%, send `75`. Their jam total increases by 15 points.',
      tip: 'Repeating or lowering the value returns `updated: false` and the highest percentage saved so far.',
    },
    de: {
      label: 'Fortschritt für den Jam speichern',
      help: 'Sende eine ganze Prozentzahl von 0 bis 100. Steigt der Fortschritt von 60 % auf 75 %, sende `75`. Die Punktzahl im Jam steigt um 15.',
      tip: 'Bei einem gleichen oder kleineren Wert erhältst du `updated: false` und den bisherigen Höchstwert.',
    },
    response: { updated: true, progress: 75 },
  },
  {
    id: 'highscore',
    method: 'POST',
    path: '/v1/highscore',
    input: { name: 'Alex', value: 83456 },
    en: {
      label: 'Submit a high score for this game',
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
      help: 'Create the achievement in the dashboard first. Send its exact ID, including capitalization. For example, the ID for “First win” could be `first_win`.',
      tip: 'Unlocking it again returns `unlocked: true` and `updated: false`. Each player counts once.',
    },
    de: {
      label: 'Erfolg freischalten',
      help: 'Lege den Erfolg zuerst im Dashboard an. Sende seine Kennung mit der richtigen Groß- und Kleinschreibung, etwa `first_win` für „Erster Sieg“.',
      tip: 'Bei einer erneuten Freischaltung erhältst du `unlocked: true` und `updated: false`. Jeder Spieler zählt einmal.',
    },
    response: { updated: true, achievement: 'first_win', unlocked: true },
  },
  {
    id: 'achievements',
    method: 'GET',
    path: '/v1/achievements',
    input: '',
    en: {
      label: 'List the game’s achievements',
      help: 'Returns the achievements you set up in the dashboard, including ones nobody has unlocked. No parameters are required.',
      tip: 'Use `achievement` to unlock an item. IDs can contain 1–64 letters (A–Z, a–z), digits, underscores or hyphens.',
    },
    de: {
      label: 'Erfolge des Spiels auflisten',
      help: 'Liefert alle im Dashboard angelegten Erfolge, auch wenn sie noch niemand freigeschaltet hat. Die Anfrage hat keine Parameter.',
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
      label: 'Get the game leaderboard',
      help: 'Returns one personal best per player. With `direction: lower`, the smallest value ranks first. Ties share a rank and appear in name order.',
      tip: 'By default you get 25 entries starting at offset 0. For the next page use `offset=25`. Choose a `limit` from 1 to 100. The ranks and `total` cover the whole leaderboard.',
    },
    de: {
      label: 'Bestenliste des Spiels abrufen',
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
