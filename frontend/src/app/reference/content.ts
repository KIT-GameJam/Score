const en = {
  title: 'Game API',
  base: 'Base URL',
  unavailable: 'Couldn’t load the base URL.',
  key: 'Required on every request. The key selects the game and environment. Omit cookies.',
  json: 'Required for POST requests. Use only the fields shown.',
  name: '3–32 ASCII letters or digits. Names are uppercased and shared within a jam and environment.',
  endpoints: 'Endpoints',
  writes:
    'The first accepted result confirms play. Repeating a result leaves it unchanged and returns updated = false.',
  request: 'Request',
  response: 'Response',
  units: 'High score units',
  direction:
    'You can change the default in the dashboard. Use the direction returned by the leaderboard (higher or lower).',
  errors: 'Limits and errors',
  quota:
    'Each key allows 600 requests per 60 seconds from the first authenticated call. Preflights are free. JSON bodies can be up to 4 KiB.',
  handling:
    'Handle errors by code. The message is for diagnostics. Browser games can read the error and Retry-After across origins.',
};

const de: typeof en = {
  title: 'Spiel-API',
  base: 'Basis-URL',
  unavailable: 'Die Basis-URL konnte nicht geladen werden.',
  key: 'Bei jeder Anfrage erforderlich. Der Schlüssel bestimmt Spiel und Umgebung. Keine Cookies mitsenden.',
  json: 'Für POST-Anfragen erforderlich. Verwende nur die gezeigten Felder.',
  name: '3–32 ASCII-Buchstaben oder Ziffern. Namen werden großgeschrieben und pro Jam und Umgebung geteilt.',
  endpoints: 'Endpunkte',
  writes:
    'Das erste gültige Ergebnis bestätigt die Teilnahme. Bei Wiederholung bleibt das Ergebnis erhalten und die API meldet updated = false.',
  request: 'Anfrage',
  response: 'Antwort',
  units: 'Einheiten für Rekorde',
  direction:
    'Du kannst die Vorgabe im Dashboard ändern. Maßgeblich ist die Richtung der Bestenliste (higher oder lower).',
  errors: 'Limits und Fehler',
  quota:
    'Pro Schlüssel sind ab der ersten authentifizierten Anfrage 600 Anfragen in 60 Sekunden erlaubt. Preflight-Anfragen zählen nicht mit. Der JSON-Inhalt darf höchstens 4 KiB groß sein.',
  handling:
    'Werte das Feld code aus. Die Meldung dient der Diagnose. Browserspiele können Fehler und Retry-After auch von einer anderen Domain aus lesen.',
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
      help: 'Check a name without recording play. Both flags are false for a new name. Here ALEX has only played another game in this jam. If played_this_game is true, suggest a different name to first-time players.',
    },
    de: {
      label: 'Spieler abfragen',
      help: 'Prüfe einen Namen, ohne die Teilnahme zu speichern. Bei einem neuen Namen sind beide Werte false. Hier hat ALEX bisher nur ein anderes Spiel im Jam gespielt. Schlage bei played_this_game = true neuen Spielern einen anderen Namen vor.',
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
      label: 'Confirm participation',
      help: 'Record play before the first result. Progress starts at zero and the personal best stays null until submitted. Confirming again preserves existing results.',
    },
    de: {
      label: 'Teilnahme bestätigen',
      help: 'Speichere die Teilnahme vor dem ersten Ergebnis. Der Fortschritt beginnt bei 0. Bis zum ersten Rekord bleibt highscore auf null. Erneutes Bestätigen erhält bisherige Ergebnisse.',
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
      help: 'Send the absolute percentage as an integer from 0 to 100. Only the highest value counts toward the jam total. Here ALEX already reached 80%.',
    },
    de: {
      label: 'Fortschritt speichern',
      help: 'Sende den absoluten Prozentwert als ganze Zahl von 0 bis 100. Nur der höchste Wert zählt für die Jam-Rangliste. Hier hat ALEX schon 80 % erreicht.',
    },
    response: { updated: false, progress: 80 },
  },
  {
    id: 'highscore',
    method: 'POST',
    path: '/v1/highscore',
    input: { name: 'Alex', value: 83456 },
    en: {
      label: 'Submit a high score',
      help: 'Send an integer from -9007199254740991 to 9007199254740991 in the game’s unit. The API returns the personal best for the configured ranking direction. Here 83456 milliseconds is 1:23.456.',
    },
    de: {
      label: 'Rekord einreichen',
      help: 'Sende eine ganze Zahl von -9007199254740991 bis 9007199254740991 in der Einheit des Spiels. Die Antwort enthält den besseren Wert gemäß der eingestellten Richtung. Hier entsprechen 83456 Millisekunden einer Zeit von 1:23,456.',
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
      help: 'Send this game’s case-sensitive achievement ID (1–64 ASCII letters, digits, underscores or hyphens). Each unlock counts once. Repeating it still returns unlocked = true.',
    },
    de: {
      label: 'Erfolg freischalten',
      help: 'Sende die Kennung des Erfolgs aus diesem Spiel (1–64 ASCII-Buchstaben, Ziffern, Unterstriche oder Bindestriche). Achte auf Groß- und Kleinschreibung. Jede Freischaltung zählt einmal. Auch bei Wiederholung bleibt unlocked = true.',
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
      help: 'No parameters. Each definition includes a stable achievement ID, a display name and a description. A game with no definitions returns an empty list.',
    },
    de: {
      label: 'Erfolge auflisten',
      help: 'Keine Parameter. Jeder Eintrag enthält die feste Kennung, den Anzeigenamen und die Beschreibung des Erfolgs. Ohne definierte Erfolge ist die Liste leer.',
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
      help: 'Both integers are optional. Set limit to 1–100 (default 25) and offset to 0–9223372036854775807 (default 0). The board ranks all personal bests before paging. Ties share a rank and sort by name.',
    },
    de: {
      label: 'Bestenliste des Spiels abrufen',
      help: 'Beide Ganzzahlen sind optional. Für limit gilt 1–100 (Standard 25), für offset 0–9223372036854775807 (Standard 0). Die Ränge gelten für alle persönlichen Rekorde über Seitengrenzen hinweg. Gleichstände teilen sich einen Rang und sind nach Namen sortiert.',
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

export const errors = [
  {
    code: '400 invalid_input',
    en: 'Check inputs and achievement IDs.',
    de: 'Prüfe Eingaben und Erfolgskennungen.',
  },
  { code: '401 invalid_key', en: 'Check the game key.', de: 'Prüfe den Spielschlüssel.' },
  { code: '403 name_unavailable', en: 'Offer another name.', de: 'Biete einen anderen Namen an.' },
  { code: '404 not_found', en: 'Check the URL.', de: 'Prüfe die URL.' },
  { code: '405 method_not_allowed', en: 'Check the HTTP method.', de: 'Prüfe die HTTP-Methode.' },
  { code: '413 body_too_large', en: 'Reduce the request size.', de: 'Verkleinere die Anfrage.' },
  {
    code: '429 rate_limited',
    en: 'Wait for the number of seconds in Retry-After.',
    de: 'Warte so viele Sekunden, wie Retry-After angibt.',
  },
  {
    code: '500 internal_error',
    en: 'Retry a limited number of times.',
    de: 'Wiederhole die Anfrage nur wenige Male.',
  },
];
