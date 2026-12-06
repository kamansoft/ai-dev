<?php

declare(strict_types=1);

namespace App;

/** Calls /health of another project on the shared network, by its alias. */
final class HttpPeers implements Peers
{
    public function health(string $alias): array
    {
        $context = stream_context_create(['http' => ['timeout' => 3, 'ignore_errors' => true]]);
        $body = @file_get_contents(sprintf('http://%s:3000/health', $alias), false, $context);
        if (false === $body) {
            throw new PeerUnreachable(sprintf("peer '%s' is not reachable", $alias));
        }

        $status = 200;
        // $http_response_header is set by file_get_contents in the calling scope.
        $first = $http_response_header[0] ?? '';
        if (1 === preg_match('#^HTTP/\S+\s+(\d{3})#', $first, $matches)) {
            $status = (int) $matches[1];
        }

        return ['peer' => $alias, 'status' => $status, 'body' => json_decode($body, true)];
    }
}
