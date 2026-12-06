<?php

declare(strict_types=1);

namespace App;

interface Peers
{
    /**
     * @return array{peer: string, status: int, body: mixed}
     *
     * @throws PeerUnreachable
     */
    public function health(string $alias): array;
}
