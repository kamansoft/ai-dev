<?php

declare(strict_types=1);

namespace App;

final class Router
{
    private const SERVICE = 'php-api';
    private const ALIAS = '/^[a-z0-9][a-z0-9-]{0,62}$/';

    public function __construct(private readonly DatabaseInfo $database, private readonly Peers $peers) {}

    /** @return array{0: int, 1: array<string, mixed>} the HTTP status and the JSON body */
    public function handle(string $path): array
    {
        if ('/health' === $path) {
            return [200, ['status' => 'ok', 'service' => self::SERVICE]];
        }

        if ('/db' === $path) {
            try {
                return [200, $this->database->info()];
            } catch (DatabaseUnavailable $exception) {
                return [503, ['error' => $exception->getMessage()]];
            }
        }

        if (str_starts_with($path, '/peers/')) {
            return $this->peer(substr($path, strlen('/peers/')));
        }

        return [404, ['error' => 'not found']];
    }

    /** @return array{0: int, 1: array<string, mixed>} */
    private function peer(string $alias): array
    {
        if (1 !== preg_match(self::ALIAS, $alias)) {
            return [400, ['error' => 'alias must be lower case letters, digits and dashes']];
        }

        try {
            return [200, $this->peers->health($alias)];
        } catch (PeerUnreachable $exception) {
            return [502, ['error' => $exception->getMessage()]];
        }
    }
}
