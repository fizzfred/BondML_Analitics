<?php
declare(strict_types=1);

namespace BondML\Catalog\Infrastructure;

use BondML\Catalog\Application\SnapshotNotFound;
use BondML\Catalog\Application\SnapshotRepository;
use BondML\Catalog\Domain\Snapshot;
use RuntimeException;

final class JsonSnapshotRepository implements SnapshotRepository
{
    public function __construct(private string $file) {}

    public function current(): Snapshot
    {
        if (!is_file($this->file)) {
            throw new SnapshotNotFound('Файл data/bonds.json не найден. Скопируйте результаты обучения: python tools/sync_public.py');
        }
        if (!is_readable($this->file)) {
            throw new RuntimeException('Нет прав на чтение data/bonds.json');
        }
        $json = @file_get_contents($this->file);
        if ($json === false) {
            throw new RuntimeException('Ошибка чтения data/bonds.json');
        }
        return Snapshot::fromJson($json);
    }
}
