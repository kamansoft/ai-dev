<?php

declare(strict_types=1);

namespace App;

interface DatabaseInfo
{
    /**
     * @return array{database: string, vector: string}
     *
     * @throws DatabaseUnavailable
     */
    public function info(): array;
}
