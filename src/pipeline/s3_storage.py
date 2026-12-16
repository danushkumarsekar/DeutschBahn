"""Amazon S3 Cloud Lakehouse synchronization helper (boto3)."""

from __future__ import annotations

import os
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

from src.pipeline.config import PipelineConfig


class S3LakehouseSync:
    """Uploads Medallion Parquet layers to Amazon S3 and builds S3 URIs for DuckDB."""

    def __init__(self, cfg: PipelineConfig) -> None:
        self.cfg = cfg
        self.bucket = cfg.aws_s3_bucket
        self.prefix = cfg.aws_s3_prefix.strip("/")
        self.region = cfg.aws_region
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client("s3", region_name=self.region)
        return self._client

    def s3_uri(self, layer: str, filename: str) -> str:
        """Return canonical s3:// URI usable by DuckDB httpfs and AWS CLI."""
        return f"s3://{self.bucket}/{self.prefix}/{layer}/{filename}"

    def verify_bucket_access(self) -> None:
        """Fail fast with a clear setup hint if AWS credentials or bucket are missing."""
        if not os.getenv("AWS_ACCESS_KEY_ID") and not os.getenv("AWS_PROFILE"):
            # Allow default boto3 credential chain (~/.aws/credentials or IAM role)
            pass
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except NoCredentialsError as exc:
            raise RuntimeError(
                "AWS credentials not found. Copy `.env.example` to `.env`, set "
                "AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, and AWS_S3_BUCKET, "
                "or run with `--storage local`."
            ) from exc
        except (ClientError, BotoCoreError) as exc:
            raise RuntimeError(
                f"Cannot access S3 bucket `{self.bucket}` in region `{self.region}`: {exc}"
            ) from exc

    def sync_layer(self, local_dir: Path, layer_name: str, suffixes: tuple[str, ...] = (".parquet",)) -> list[str]:
        """Upload all matching files from a local Medallion directory to Amazon S3."""
        self.verify_bucket_access()
        uploaded: list[str] = []
        for file_path in sorted(local_dir.iterdir()):
            if file_path.is_file() and file_path.suffix.lower() in suffixes:
                key = f"{self.prefix}/{layer_name}/{file_path.name}"
                self.client.upload_file(str(file_path), self.bucket, key)
                uri = f"s3://{self.bucket}/{key}"
                size_mb = file_path.stat().st_size / 1e6
                print(f"  [S3] Uploaded {file_path.name} ({size_mb:.2f} MB) -> {uri}")
                uploaded.append(uri)
        return uploaded
