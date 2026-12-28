import { describe, expect, it } from 'vitest';
import { percentage, score } from './format';
import { Unit } from './models';

describe('score displays', () => {
  const cases: [Unit, number, string, string][] = [
    ['points', 12500, '12,500 pts', '12.500 Pkt.'],
    ['time_ms', 83456, '01:23.456', '01:23,456'],
    ['survival_ms', 272100, '04:32.100', '04:32,100'],
    ['distance_cm', 12550, '125.50 m', '125,50 m'],
    ['shortest_cm', 320, '3.20 m', '3,20 m'],
    ['percentage', 9850, '98.50%', '98,50\u00a0%'],
    ['count', 42, '42', '42'],
    ['currency', 1250, '12.50', '12,50'],
    ['currency', -1, '-0.01', '-0,01'],
    ['currency', Number.MAX_SAFE_INTEGER, '90,071,992,547,409.91', '90.071.992.547.409,91'],
    ['time_ms', -1, '-00:00.001', '-00:00,001'],
    ['points', 0, '0 pts', '0 Pkt.'],
  ];
  it.each(cases)('formats %s %d in both languages', (unit, value, en, de) => {
    expect(score(value, unit, 'en')).toBe(en);
    expect(score(value, unit, 'de')).toBe(de);
  });
  it('distinguishes whole progress and rarity from hundredth-percent scores', () => {
    expect(percentage(80, 'en')).toBe('80%');
    expect(percentage(800 / 9, 'en')).toBe('88.9%');
    expect(percentage(0.01, 'en')).toBe('<0.1%');
    expect(percentage(99.98, 'de')).toBe('>99,9\u00a0%');
    expect(percentage(100, 'en')).toBe('100%');
    expect(percentage(12.5, 'de')).toBe('12,5\u00a0%');
  });
});
