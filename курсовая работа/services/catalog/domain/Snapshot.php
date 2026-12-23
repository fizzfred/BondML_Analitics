<?php
declare(strict_types=1);

namespace BondML\Catalog\Domain;

use UnexpectedValueException;

final class Snapshot
{
    private function __construct(private string $json) {}

    public static function fromJson(string $json): self
    {
        $data = json_decode($json);
        if (!is_object($data) || !isset($data->bonds) || !is_array($data->bonds)) {
            throw new UnexpectedValueException('data/bonds.json повреждён: ожидается объект со списком bonds');
        }
        return new self($json);
    }

    public function json(): string
    {
        return $this->json;
    }
}
