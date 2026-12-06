import { BadGatewayException, Injectable } from '@nestjs/common';

export interface PeerHealth {
  peer: string;
  status: number;
  body: unknown;
}

/** Calls the /health endpoint of another project on the shared network, by its alias. */
@Injectable()
export class PeersService {
  async health(alias: string): Promise<PeerHealth> {
    try {
      const response = await fetch(`http://${alias}:3000/health`, {
        signal: AbortSignal.timeout(3000),
      });
      return {
        peer: alias,
        status: response.status,
        body: (await response.json()) as unknown,
      };
    } catch {
      throw new BadGatewayException(`peer '${alias}' is not reachable`);
    }
  }
}
