<?php

declare(strict_types=1);

use App\HttpPeers;
use App\PgDatabaseInfo;
use App\Router;

require __DIR__ . '/../vendor/autoload.php';

$router = new Router(PgDatabaseInfo::fromEnvironment(getenv()), new HttpPeers());
$uri = $_SERVER['REQUEST_URI'] ?? '/';
$path = parse_url(is_string($uri) ? $uri : '/', PHP_URL_PATH);
[$status, $body] = $router->handle(is_string($path) ? $path : '/');

http_response_code($status);
header('Content-Type: application/json');
echo json_encode($body, JSON_THROW_ON_ERROR);
