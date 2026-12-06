<?php

declare(strict_types=1);

namespace App;

use PDO;
use PDOException;

/** Reads the database name and a pgvector value over PDO; one short-lived connection per request. */
final class PgDatabaseInfo implements DatabaseInfo
{
    public function __construct(private readonly string $dsn, private readonly string $user, private readonly string $password) {}

    /** @param array<string, string> $env the standard PG* variables the ai-dev compose override sets */
    public static function fromEnvironment(array $env): self
    {
        $dsn = sprintf(
            'pgsql:host=%s;port=%s;dbname=%s;connect_timeout=3',
            $env['PGHOST'] ?? 'localhost',
            $env['PGPORT'] ?? '5432',
            $env['PGDATABASE'] ?? 'postgres',
        );

        return new self($dsn, $env['PGUSER'] ?? 'postgres', $env['PGPASSWORD'] ?? '');
    }

    public function info(): array
    {
        try {
            $pdo = new PDO($this->dsn, $this->user, $this->password, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
            $statement = $pdo->query("select current_database() as database, '[1,2,3]'::vector::text as vector");
            $row = false === $statement ? false : $statement->fetch(PDO::FETCH_ASSOC);
        } catch (PDOException $exception) {
            throw DatabaseUnavailable::because($exception);
        }

        if (!is_array($row) || !is_string($row['database'] ?? null) || !is_string($row['vector'] ?? null)) {
            throw DatabaseUnavailable::because(new \UnexpectedValueException('the query returned no usable row'));
        }

        return ['database' => $row['database'], 'vector' => $row['vector']];
    }
}
