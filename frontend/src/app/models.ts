export type Direction = 'higher' | 'lower';

export const units = {
  points: 'higher',
  time_ms: 'lower',
  survival_ms: 'higher',
  distance_cm: 'higher',
  shortest_cm: 'lower',
  percentage: 'higher',
  count: 'higher',
  currency: 'higher',
} as const satisfies Record<string, Direction>;

export type Unit = keyof typeof units;

export interface Jam {
  id: number;
  name: string;
}

interface JamChoice extends Jam {
  registration: 'open' | 'owned' | 'unavailable';
}

export interface JamPreview extends JamChoice {
  game_count: number;
  player_count: number;
}

export interface JamList {
  jams: JamPreview[];
}

export interface Standing {
  name: string;
  rank: number;
  total: number;
}

export interface Game {
  id: number;
  title: string;
}

export interface JamPage extends JamChoice {
  total: number;
  games: (Game & { player_count: number })[];
  standings: Standing[];
}

export interface Achievement {
  identifier: string;
  name: string;
  description: string;
}

export interface GameSettings extends Game {
  unit: Unit;
  direction: Direction;
}

export interface GamePage extends GameSettings {
  total: number;
  jam: Jam;
  entries: { name: string; rank: number; value: number }[];
  achievements: (Achievement & { unlocks: number; players: number; rarity: number | null })[];
}

export interface PlayerPage {
  name: string;
  jam: Jam;
  total: number;
  games: (GameSettings & {
    progress: number;
    highscore: number | null;
    achievements: Achievement[];
  })[];
}

export interface Session {
  user: { name: string; staff: boolean } | null;
  login_available: boolean;
  api_base_url: string;
}

export type Environment = 'development' | 'production';
export type KeyAction = 'create' | 'rotate' | 'revoke';
export type ResetScope = 'highscore' | 'full';

export interface OwnerGame extends GameSettings {
  jam: Jam;
  board_locked: boolean;
  achievement_count: number;
  achievement_limit: number;
  keys: { environment: Environment; prefix: string; active: boolean }[];
  achievements: Achievement[];
}
