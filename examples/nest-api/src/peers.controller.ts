import { Controller, Get, Inject, Param } from '@nestjs/common';
import { ParseAliasPipe } from './parse-alias.pipe.js';
import { PeersService, type PeerHealth } from './peers.service.js';

@Controller('peers')
export class PeersController {
  constructor(@Inject(PeersService) private readonly peers: PeersService) {}

  @Get(':alias')
  health(@Param('alias', ParseAliasPipe) alias: string): Promise<PeerHealth> {
    return this.peers.health(alias);
  }
}
