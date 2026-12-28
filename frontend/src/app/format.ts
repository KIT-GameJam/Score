import { Unit } from './models';

export type Language = 'en' | 'de';

const integers = {
  en: new Intl.NumberFormat('en-US'),
  de: new Intl.NumberFormat('de-DE'),
};
const decimal = { en: '.', de: ',' };
const percent = { en: '%', de: '\u00a0%' };

export function integer(value: number, language: Language): string {
  return integers[language].format(value);
}

export function percentage(value: number, language: Language): string {
  // Keep tiny shares distinct from none or all. Game score units use exact integers below.
  const boundary = value > 0 && value < 0.1 ? '<' : value < 100 && value > 99.9 ? '>' : '';
  const shown = boundary === '<' ? 0.1 : boundary === '>' ? 99.9 : Math.round(value * 10) / 10;
  return boundary + integer(shown, language) + percent[language];
}

export function score(value: number, unit: Unit, language: Language): string {
  const magnitude = Math.abs(value);
  const sign = value < 0 ? '-' : '';
  const pad = (n: number, digits = 2) => String(n).padStart(digits, '0');

  switch (unit) {
    case 'time_ms':
    case 'survival_ms': {
      const ms = pad(magnitude % 1000, 3);
      const seconds = pad(Math.floor(magnitude / 1000) % 60);
      const minutes = pad(Math.floor(magnitude / 60000));
      return sign + minutes + ':' + seconds + decimal[language] + ms;
    }
    case 'currency':
    case 'distance_cm':
    case 'shortest_cm':
    case 'percentage': {
      // Split before formatting. Dividing a large integer by 100 first loses cents.
      const whole = integer(Math.floor(magnitude / 100), language);
      const part = pad(magnitude % 100);
      const suffix = unit === 'percentage' ? percent[language] : unit === 'currency' ? '' : ' m';
      return sign + whole + decimal[language] + part + suffix;
    }
    case 'points':
      return integer(value, language) + (language === 'de' ? ' Pkt.' : ' pts');
    case 'count':
      return integer(value, language);
  }
}
