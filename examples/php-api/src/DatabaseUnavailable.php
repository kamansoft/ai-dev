<?php

declare(strict_types=1);

namespace App;

use Throwable;

/** The database could not be queried. */
final class DatabaseUnavailable extends \RuntimeException
{
    public static function because(Throwable $previous): self
    {
        return new self('database not reachable', 0, $previous);
    }
}
