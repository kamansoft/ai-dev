import {
  Injectable,
  Logger,
  ServiceUnavailableException,
  type OnModuleDestroy,
} from '@nestjs/common';
import pg from 'pg';

export interface DbInfo {
  database: string;
  vector: string;
}

@Injectable()
export class DbService implements OnModuleDestroy {
  private readonly logger = new Logger(DbService.name);
  // pg reads PGHOST, PGPORT, PGDATABASE, PGUSER and PGPASSWORD from the environment set by the ai-dev compose override.
  private readonly pool = new pg.Pool();

  async info(): Promise<DbInfo> {
    try {
      const result = await this.pool.query<DbInfo>(
        `select current_database() as database, '[1,2,3]'::vector::text as vector`,
      );
      const row = result.rows[0];
      if (row === undefined) {
        throw new Error('the query returned no row');
      }
      return row;
    } catch (error: unknown) {
      this.logger.error(
        error instanceof Error ? error.message : 'unknown database error',
      );
      throw new ServiceUnavailableException('database not reachable');
    }
  }

  async onModuleDestroy(): Promise<void> {
    await this.pool.end();
  }
}
