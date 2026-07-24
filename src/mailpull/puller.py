from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import date, datetime, timedelta

from .account_sync import sync_accounts
from .config import load_settings
from .db import ManifestRepository
from .notifier import RunReport, send_run_report
from .moira_images import MoiraImageCollector
from .parser import parse_eml
from .sftp_client import SecureSftpClient

LOG = logging.getLogger("mailpull")


def parse_candidates(repo, target_date: str, limit: int = 0, reparse: bool = False, image_collector=None) -> tuple[int, int]:
    parsed_count = parse_failed = 0
    candidates = repo.load_parse_candidates(target_date, limit, include_parsed=reparse)
    total = len(candidates)
    LOG.info(
        "[PARSER] Candidate scan complete date=%s total=%s reparse=%s limit=%s",
        target_date,
        total,
        reparse,
        limit or "none",
    )
    if total == 0:
        LOG.info("[PARSER] No EML files to parse date=%s", target_date)
        return 0, 0

    run_started = time.monotonic()
    for index, (manifest_id, local_path) in enumerate(candidates, 1):
        item_started = time.monotonic()
        LOG.info(
            "[PARSER] START file=%s/%s manifest_id=%s path=%s",
            index,
            total,
            manifest_id,
            local_path,
        )
        try:
            if image_collector and hasattr(image_collector, "begin_message"):
                image_collector.begin_message()
            if not local_path.is_file():
                raise FileNotFoundError(f"Local EML does not exist: {local_path}")
            integrity_ok, expected_hash, actual_hash = repo.verify_local_eml(manifest_id, local_path)
            if not integrity_ok:
                LOG.warning(
                    "[PARSER] HASH MISMATCH - parsing continues manifest_id=%s path=%s expected=%s actual=%s",
                    manifest_id, local_path, expected_hash or "missing", actual_hash,
                )
            parsed_mail = parse_eml(local_path, image_collector=image_collector)
            image_events = image_collector.drain_events() if image_collector and hasattr(image_collector, "drain_events") else []
            repo.save_parsed_mail(manifest_id, parsed_mail, image_events=image_events)
            parsed_count += 1
            image_ok = sum(1 for event in image_events if event.status == "success")
            image_failed = sum(1 for event in image_events if event.status == "failed")
            LOG.info(
                "[PARSER] OK file=%s/%s manifest_id=%s elapsed=%.2fs attachments=%s remote_images_ok=%s remote_images_failed=%s",
                index,
                total,
                manifest_id,
                time.monotonic() - item_started,
                len(parsed_mail.attachments),
                image_ok,
                image_failed,
            )
        except Exception as exc:
            parse_failed += 1
            image_events = image_collector.drain_events() if image_collector and hasattr(image_collector, "drain_events") else []
            repo.record_inline_download_events(manifest_id, image_events)
            repo.mark_parse_failed(manifest_id, str(exc))
            LOG.exception(
                "[PARSER] FAIL file=%s/%s manifest_id=%s elapsed=%.2fs path=%s error=%s",
                index,
                total,
                manifest_id,
                time.monotonic() - item_started,
                local_path,
                exc,
            )
        if index % 50 == 0 or index == total:
            elapsed = time.monotonic() - run_started
            rate = index / elapsed if elapsed > 0 else 0.0
            remaining = (total - index) / rate if rate > 0 else 0.0
            LOG.info(
                "[PARSER] PROGRESS processed=%s/%s success=%s failed=%s rate=%.2f files/sec eta=%.0fs",
                index,
                total,
                parsed_count,
                parse_failed,
                rate,
                remaining,
            )
    LOG.info(
        "[PARSER] COMPLETE date=%s total=%s success=%s failed=%s elapsed=%.2fs",
        target_date,
        total,
        parsed_count,
        parse_failed,
        time.monotonic() - run_started,
    )
    return parsed_count, parse_failed


def _download(settings, repo, target_date: str) -> dict[str, int]:
    result = dict(remote_found=0, skipped=0, downloaded=0, missing=0, failed=0, deferred=0)
    with SecureSftpClient(settings) as client:
        # V6.3.3: one-pass filesystem walk. No second stability scan.
        snapshot = client.snapshot_for_date(target_date)
        result["remote_found"] = len(snapshot)
        existing = repo.load_existing_downloads(settings.sftp_host, snapshot)
        pending = [item for item in snapshot if repo.identity(settings.sftp_host, item) not in existing]
        result["skipped"] = len(snapshot) - len(pending)
        before_limit = len(pending)
        if settings.max_files_per_run > 0:
            pending = pending[:settings.max_files_per_run]
        result["deferred"] = max(0, before_limit - len(pending))

        # Persist discovery before transfer so a file deleted between scan and
        # download remains auditable as MISSING in the manifest.
        repo.mark_discovered_many(settings.sftp_host, pending)
        total = len(pending)
        LOG.info(
            "Download queue prepared remote_found=%s pending=%s skipped=%s deferred=%s",
            len(snapshot),
            total,
            result["skipped"],
            result["deferred"],
        )

        for index, item in enumerate(pending, 1):
            success = False
            for attempt in range(1, settings.transfer_retry_count + 1):
                try:
                    repo.mark_attempt(settings.sftp_host, item)
                    local_path, digest = client.download_verified(item, settings.target_dir)
                    repo.mark_downloaded(settings.sftp_host, item, local_path, digest)
                    try:
                        local_path.chmod(0o444)
                    except OSError as chmod_exc:
                        LOG.warning('[EVIDENCE] Could not set read-only attribute path=%s error=%s', local_path, chmod_exc)
                    result["downloaded"] += 1
                    success = True
                    break
                except FileNotFoundError as exc:
                    result["missing"] += 1
                    success = True
                    repo.mark_missing(settings.sftp_host, item, str(exc))
                    LOG.warning("Remote file missing after discovery path=%s", item.remote_path)
                    break
                except Exception as exc:
                    if attempt < settings.transfer_retry_count:
                        repo.mark_retry(settings.sftp_host, item, str(exc))
                        LOG.warning(
                            "Download retry path=%s attempt=%s/%s error=%s",
                            item.remote_path,
                            attempt,
                            settings.transfer_retry_count,
                            exc,
                        )
                        time.sleep(settings.transfer_retry_wait_seconds)
                    else:
                        result["failed"] += 1
                        repo.mark_failed(settings.sftp_host, item, str(exc))
                        LOG.exception("Download failed: %s", item.remote_path)

            if index % settings.download_progress_every_files == 0 or index == total:
                LOG.info(
                    "Download progress files=%s/%s downloaded=%s missing=%s failed=%s",
                    index,
                    total,
                    result["downloaded"],
                    result["missing"],
                    result["failed"],
                )

            if success and settings.sleep_between_files > 0:
                time.sleep(settings.sleep_between_files)
    return result


def run(env_file=None, date_key=None, mode="all", reparse=False) -> int:
    started = datetime.now()
    settings = load_settings(env_file)
    target_date = date_key or (date.today() - timedelta(days=settings.transfer_date_offset_days)).strftime("%Y%m%d")
    datetime.strptime(target_date, "%Y%m%d")
    LOG.info("=" * 78)
    LOG.info(
        "[RUN] START version=6.6R2 mode=%s date=%s reparse=%s env_file=%s",
        mode,
        target_date,
        reparse,
        env_file or "default",
    )
    LOG.info(
        "[RUN] SETTINGS moira_image_enabled=%s moira_base_url=%s moira_auth_type=%s ssl_verify=%s image_store=%s",
        settings.moira_image_enabled,
        settings.moira_base_url,
        settings.moira_auth_type,
        settings.moira_verify_ssl,
        settings.moira_image_store_dir,
    )
    stage_names = {"all": "전체 실행(Account Sync+다운로드+파싱)", "download": "Account Sync 및 메일 다운로드", "parse": "EML 파싱 및 메타데이터 저장", "verify": "원본 EML 무결성 검증", "index": "OpenSearch 색인"}
    details: dict[str, object] = {"기준일": target_date}
    rc = 1
    result_text = "실패"

    def execute_stages(repo: ManifestRepository) -> int:
        nonlocal rc, result_text
        image_collector = None
        if mode in {"all", "parse"} and settings.moira_image_enabled:
            image_collector = MoiraImageCollector(
                base_url=settings.moira_base_url,
                username=settings.moira_username,
                password=settings.moira_password,
                auth_type=settings.moira_auth_type,
                login_path=settings.moira_login_path,
                username_field=settings.moira_username_field,
                password_field=settings.moira_password_field,
                extra_form=settings.moira_login_extra_form,
                verify_ssl=settings.moira_verify_ssl,
                timeout_seconds=settings.moira_image_timeout,
                max_bytes=settings.moira_image_max_bytes,
                retry_count=settings.moira_image_retry_count,
                retry_wait_seconds=settings.moira_image_retry_wait_seconds,
            )
        if mode in {"all", "download"} and settings.account_sync_enabled:
            sync_result = sync_accounts(settings.account_db_dsn, settings.db_dsn)
            details.update({"계정 동기화": sync_result.upserted, "비활성 계정": sync_result.closed})
        if mode in {"all", "download"}:
            details.update(_download(settings, repo, target_date))
        if mode in {"all", "parse"}:
            parsed, parse_failed = parse_candidates(repo, target_date, settings.max_parse_files_per_run, reparse, image_collector=image_collector)
            details.update({"파싱 성공": parsed, "파싱 실패": parse_failed})
        if mode == 'verify':
            verified, verify_failed = repo.verify_candidates(target_date, settings.max_parse_files_per_run)
            details.update({'무결성 정상': verified, '무결성 실패': verify_failed})
        if mode == "index":
            if settings.opensearch_enabled:
                raise NotImplementedError("OpenSearch indexer is reserved for the next implementation step")
            details["색인 상태"] = "OPENSEARCH_ENABLED=false - 예약 단계"
        failures = int(details.get('failed', 0)) + int(details.get('파싱 실패', 0)) + int(details.get('무결성 실패', 0))
        rc = 0 if failures == 0 else 2
        result_text = "성공" if rc == 0 else "일부 실패"
        return rc

    try:
        repo = ManifestRepository(settings.db_dsn, settings.company_domains, settings.attachment_store_dir or settings.moira_image_store_dir, settings.extract_attachments)
        repo.initialize()

        if mode in {"all", "download"}:
            lock_name = "mailpull.download"
            LOG.info("Checking PostgreSQL advisory lock job=%s", lock_name)
            with repo.job_lock(lock_name) as acquired:
                if not acquired:
                    details["중복 실행"] = "다른 다운로드 작업이 실행 중이어서 시작하지 않음"
                    LOG.warning(
                        "Download skipped: PostgreSQL advisory lock is already held job=%s",
                        lock_name,
                    )
                    rc = 10
                    result_text = "중복 실행으로 건너뜀"
                    return rc
                LOG.info("PostgreSQL advisory lock acquired job=%s", lock_name)
                try:
                    return execute_stages(repo)
                finally:
                    LOG.info("PostgreSQL advisory lock releasing job=%s", lock_name)

        return execute_stages(repo)
    except Exception as exc:
        details["오류"] = f"{type(exc).__name__}: {exc}"
        LOG.exception("Stage failed: %s", mode)
        rc = 3
        result_text = "실패"
        return rc
    finally:
        ended = datetime.now()
        LOG.info(
            "[RUN] END version=6.6R2 mode=%s date=%s rc=%s result=%s elapsed=%.2fs details=%s",
            mode,
            target_date,
            rc,
            result_text,
            (ended - started).total_seconds(),
            details,
        )
        LOG.info("=" * 78)
        send_run_report(settings, RunReport(stage_names.get(mode, mode), started, ended, rc, result_text, details))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--env-file")
    p.add_argument("--date", help="YYYYMMDD; default is configured offset date")
    p.add_argument("--mode", choices=["all", "download", "parse", "verify", "index"], default="all")
    p.add_argument("--download-only", action="store_true", help="Alias for --mode download")
    p.add_argument("--parse-only", action="store_true", help="Alias for --mode parse")
    p.add_argument("--index-only", action="store_true", help="Alias for --mode index")
    p.add_argument("--verify-only", action="store_true", help="Alias for --mode verify")
    p.add_argument("--reparse", action="store_true")
    p.add_argument("--log-level", default="INFO")
    p.add_argument("--log-file", help="Also write logs to this UTF-8 file")
    args = p.parse_args()
    mode = "download" if args.download_only else "parse" if args.parse_only else "verify" if args.verify_only else "index" if args.index_only else args.mode

    level = getattr(logging, args.log_level.upper(), logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s %(message)s")
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.handlers.clear()

    console = logging.StreamHandler()
    console.setLevel(level)
    console.setFormatter(formatter)
    root_logger.addHandler(console)

    if args.log_file:
        log_path = Path(args.log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=20 * 1024 * 1024,
            backupCount=10,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
        LOG.info("[LOG] File logging enabled path=%s max_size=20MB backups=10", log_path)

    raise SystemExit(run(args.env_file, args.date, mode, args.reparse))

if __name__ == "__main__":
    main()
