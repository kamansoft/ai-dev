<?php

declare(strict_types=1);

namespace App\Tests;

use App\DatabaseInfo;
use App\DatabaseUnavailable;
use App\PeerUnreachable;
use App\Peers;
use App\Router;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\Attributes\Test;
use PHPUnit\Framework\TestCase;

final class RouterTest extends TestCase
{
    /** @return list<array{0: string}> */
    public static function invalidAliases(): array
    {
        return [['a/b'], ['a:80'], ['UPPER'], ['a b'], ['-a'], ['127.0.0.1/x']];
    }

    #[Test]
    public function healthNamesTheService(): void
    {
        [$status, $body] = $this->router()->handle('/health');

        self::assertSame(200, $status);
        self::assertSame(['status' => 'ok', 'service' => 'php-api'], $body);
    }

    #[Test]
    public function unknownPathIsNotFound(): void
    {
        [$status] = $this->router()->handle('/nope');

        self::assertSame(404, $status);
    }

    #[Test]
    #[DataProvider('invalidAliases')]
    public function peerAliasIsValidated(string $alias): void
    {
        [$status] = $this->router()->handle('/peers/' . $alias);

        self::assertSame(400, $status);
    }

    #[Test]
    public function peerIsCalledByAlias(): void
    {
        $peers = new class implements Peers {
            public ?string $called = null;

            public function health(string $alias): array
            {
                $this->called = $alias;

                return ['peer' => $alias, 'status' => 200, 'body' => ['status' => 'ok']];
            }
        };

        [$status, $body] = $this->router(peers: $peers)->handle('/peers/nest-api');

        self::assertSame(200, $status);
        self::assertSame('nest-api', $peers->called);
        self::assertSame('nest-api', $body['peer']);
    }

    #[Test]
    public function unreachablePeerIsBadGateway(): void
    {
        $peers = new class implements Peers {
            public function health(string $alias): array
            {
                throw new PeerUnreachable('peer is not reachable');
            }
        };

        [$status] = $this->router(peers: $peers)->handle('/peers/gone');

        self::assertSame(502, $status);
    }

    #[Test]
    public function databaseFailureIsServiceUnavailable(): void
    {
        $database = new class implements DatabaseInfo {
            public function info(): array
            {
                throw DatabaseUnavailable::because(new \RuntimeException('down'));
            }
        };

        [$status, $body] = $this->router(database: $database)->handle('/db');

        self::assertSame(503, $status);
        self::assertSame(['error' => 'database not reachable'], $body);
    }

    private function router(?DatabaseInfo $database = null, ?Peers $peers = null): Router
    {
        return new Router(
            $database ?? new class implements DatabaseInfo {
                public function info(): array
                {
                    return ['database' => 'test', 'vector' => '[1,2,3]'];
                }
            },
            $peers ?? new class implements Peers {
                public function health(string $alias): array
                {
                    return ['peer' => $alias, 'status' => 200, 'body' => null];
                }
            },
        );
    }
}
