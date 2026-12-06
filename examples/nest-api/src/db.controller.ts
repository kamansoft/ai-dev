import { Controller, Get, Inject } from '@nestjs/common';
import { DbService, type DbInfo } from './db.service.js';

@Controller('db')
export class DbController {
  constructor(@Inject(DbService) private readonly db: DbService) {}

  @Get()
  info(): Promise<DbInfo> {
    return this.db.info();
  }
}
