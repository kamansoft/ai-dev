import { BadGatewayException } from '@nestjs/common';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { PeersService } from './peers.service.js';

describe('PeersService', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('calls the peer by alias on port 3000 and returns its answer', async () => {
    const fetchMock = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValue(
        Response.json({ status: 'ok', service: 'python-api' }),
      );

    const result = await new PeersService().health('python-api');

    expect(fetchMock).toHaveBeenCalledWith(
      'http://python-api:3000/health',
      expect.anything(),
    );
    expect(result).toEqual({
      peer: 'python-api',
      status: 200,
      body: { status: 'ok', service: 'python-api' },
    });
  });

  it('answers 502 when the peer cannot be reached', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(
      new Error('getaddrinfo ENOTFOUND'),
    );

    await expect(new PeersService().health('gone')).rejects.toBeInstanceOf(
      BadGatewayException,
    );
  });
});
