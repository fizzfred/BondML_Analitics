<?php
declare(strict_types=1);

use BondML\Catalog\Infrastructure\JsonSnapshotRepository;
use BondML\Catalog\Interfaces\BondsController;

require_once __DIR__ . '/domain/Snapshot.php';
require_once __DIR__ . '/application/SnapshotRepository.php';
require_once __DIR__ . '/application/SnapshotNotFound.php';
require_once __DIR__ . '/infrastructure/JsonSnapshotRepository.php';
require_once __DIR__ . '/interfaces/BondsController.php';

return static function (string $file): BondsController {
    return new BondsController(new JsonSnapshotRepository($file));
};
