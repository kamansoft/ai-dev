import { Module } from '@nestjs/common';
import { DbController } from './db.controller.js';
import { DbService } from './db.service.js';
import { HealthController } from './health.controller.js';
import { PeersController } from './peers.controller.js';
import { PeersService } from './peers.service.js';

@Module({
  controllers: [HealthController, DbController, PeersController],
  providers: [DbService, PeersService],
})
export class AppModule {}
