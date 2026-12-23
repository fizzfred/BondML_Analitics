<?php
declare(strict_types=1);

namespace BondML\Catalog\Application;

use BondML\Catalog\Domain\Snapshot;

interface SnapshotRepository
{
    public function current(): Snapshot;
}
