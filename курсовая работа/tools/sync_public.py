"""Переносит результаты обучения из Google Colab в сайт (public/).

Варианты запуска (Windows: python, Mac: python3):

    python3 tools/sync_public.py                                   # результаты уже лежат в output/
    python3 tools/sync_public.py --source ~/Downloads/BondML_Results.zip      # ZIP, скачанный из Colab
    python3 tools/sync_public.py --source "~/Library/CloudStorage/GoogleDrive-почта/My Drive/BondML/output"
                                                                   # папка output/ из Google Drive

Проверяет, что обучение прошло на реальных данных, и не трогает сайт, если запуск был неудачным.
"""
from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.files import atomic_file
from services.logging_config import add_logging_arguments, configure_logging

LOG = logging.getLogger("bondml.publish")

OUT, PUB = ROOT / "output", ROOT / "public"
FILES = ["model.json", "bonds.json", "metrics.json", "test_predictions.csv"]


def check_status(folder: Path) -> str | None:
    status_file = folder / "STATUS.json"
    if not status_file.exists():
        return f"нет {status_file} — обучение не выполнялось или папка не та"
    status = json.loads(status_file.read_text(encoding="utf-8"))
    if status.get("status") != "trained_on_real_data":
        return f"обучение завершилось неудачно: {status}"
    missing = [f for f in FILES if not (folder / f).exists()]
    if missing:
        return f"в {folder} не хватает файлов: {missing}"
    return None


def import_source(source: Path) -> int:
    """Копирует output/ из ZIP или папки (например, Google Drive) в output/ проекта."""
    source = source.expanduser().resolve()
    if not source.exists():
        LOG.error("Источник не найден: %s", source)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        if source.is_file() and source.suffix.lower() == ".zip":
            with zipfile.ZipFile(source) as z:
                names = [n for n in z.namelist() if n.startswith("output/") and ".." not in n]
                if not names:
                    LOG.error("В архиве нет папки output/ с результатами BondML")
                    return 1
                z.extractall(tmp, members=names)
            folder = Path(tmp) / "output"
        elif source.is_dir():
            folder = source / "output" if (source / "output" / "STATUS.json").exists() else source
        else:
            LOG.error("--source должен указывать на ZIP из Colab или на папку output/")
            return 1
        problem = check_status(folder)
        if not problem and not str(folder).startswith(tmp):
            staged = Path(tmp) / "staged_output"
            shutil.copytree(folder, staged)  # копия до резервирования: источник может быть внутри проекта
            folder = staged
        if problem:
            LOG.error("Результаты не импортированы: %s", problem)
            return 1
        if OUT.exists():
            backup = ROOT / "output_previous"
            shutil.rmtree(backup, ignore_errors=True)
            shutil.copytree(OUT, backup)
            LOG.info("Старые результаты сохранены в %s/", backup.name)
        shutil.copytree(folder, OUT, dirs_exist_ok=True)
        LOG.info("Результаты скопированы в output/ из %s", source)
    return 0



def publish_assets(source: Path) -> dict | None:
    status_file = source / "STATUS.json"
    initial_status = status_file.read_bytes()
    if json.loads(initial_status).get("status") != "trained_on_real_data":
        return None

    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        for name in FILES:
            shutil.copy2(source / name, stage / name)
        charts = stage / "charts"
        charts.mkdir()
        for png in (source / "charts").glob("*.png"):
            shutil.copy2(png, charts / png.name)
        if status_file.read_bytes() != initial_status:
            return None

        assets = [(stage / name, PUB / "data" / name) for name in FILES]
        assets += [(png, PUB / "charts" / png.name) for png in charts.glob("*.png")]
        assets.append((ROOT / "js" / "predict.js", PUB / "js" / "predict.js"))
        for staged, destination in assets:
            with atomic_file(destination) as temporary:
                shutil.copy2(staged, temporary)
        return json.loads((stage / "metrics.json").read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Обновить сайт результатами обучения из Colab")
    parser.add_argument("--source", type=Path, help="ZIP из Colab или папка output/ (например, в Google Drive)")
    add_logging_arguments(parser)
    args = parser.parse_args()
    configure_logging(args.log_level, args.log_file)
    if args.source and import_source(args.source):
        return 1
    problem = check_status(OUT)
    if problem:
        LOG.error("Сайт не обновлён: %s", problem)
        return 1
    metrics = publish_assets(OUT)
    if metrics is None:
        LOG.error("Сайт не обновлён: результаты изменились во время копирования")
        return 1
    if (ROOT / "report.md").is_file():
        try:
            from tools import build_report_html
            build_report_html.main()
        except ImportError:
            LOG.warning("Для пересборки HTML-отчёта нужен пакет markdown")
    rf = metrics["metrics"]["random_forest"]
    LOG.info("Сайт обновлён в %s", PUB)
    LOG.info("Период %s — %s, облигаций %d, MAE RF %s, R² %s",
             metrics["observation_start"], metrics["observation_end"], metrics["total_bonds"],
             rf["mae_pp"], rf["r2"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
