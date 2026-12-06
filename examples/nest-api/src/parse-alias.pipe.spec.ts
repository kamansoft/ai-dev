import { BadRequestException } from '@nestjs/common';
import { describe, expect, it } from 'vitest';
import { ParseAliasPipe } from './parse-alias.pipe.js';

describe('ParseAliasPipe', () => {
  const pipe = new ParseAliasPipe();

  it('accepts a network alias', () => {
    expect(pipe.transform('python-api')).toBe('python-api');
  });

  it.each(['', 'a/b', 'a:80', 'UPPER', 'a b', '-a', '127.0.0.1/x'])(
    'rejects %j',
    (value) => {
      expect(() => pipe.transform(value)).toThrow(BadRequestException);
    },
  );
});
