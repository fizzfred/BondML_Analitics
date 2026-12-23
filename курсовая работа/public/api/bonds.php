<?php
declare(strict_types=1);

$controller = require dirname(__DIR__, 2) . '/services/catalog/bootstrap.php';
$file = dirname(__DIR__) . '/data/bonds.json';
$controller($file)->handle($_SERVER['REQUEST_METHOD'] ?? 'GET');
