<?php
declare(strict_types=1);

namespace BondML\Catalog\Interfaces;

use BondML\Catalog\Application\SnapshotNotFound;
use BondML\Catalog\Application\SnapshotRepository;
use RuntimeException;

final class BondsController
{
    public function __construct(private SnapshotRepository $repository) {}

    public function handle(string $method): void
    {
        header('Content-Type: application/json; charset=utf-8');
        header('X-Content-Type-Options: nosniff');
        header('Cache-Control: no-cache');

        if ($method !== 'GET' && $method !== 'HEAD') {
            header('Allow: GET, HEAD');
            $this->respond(405, $this->error('Метод не поддерживается, используйте GET'), $method);
            return;
        }

        try {
            $snapshot = $this->repository->current();
        } catch (SnapshotNotFound $failure) {
            $this->respond(404, $this->error($failure->getMessage()), $method);
            return;
        } catch (RuntimeException $failure) {
            $this->respond(500, $this->error($failure->getMessage()), $method);
            return;
        }
        $this->respond(200, $snapshot->json(), $method);
    }

    private function error(string $message): string
    {
        return json_encode(['error' => $message], JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR);
    }

    private function respond(int $status, string $body, string $method): void
    {
        http_response_code($status);
        if ($method !== 'HEAD') {
            echo $body;
        }
    }
}
