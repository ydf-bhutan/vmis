"""Check or explicitly configure browser access to the configured private bucket.

Run from server: python -m scripts.configure_storage_cors --apply
Existing rules are retained. This does not alter bucket access policies.
"""

import argparse
import asyncio
import json

from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import get_settings
from app.integrations.object_storage.exceptions import ObjectStorageError
from app.integrations.object_storage.s3 import S3ObjectStorageBackend


async def configure(apply: bool) -> None:
    settings = get_settings()
    if not settings.storage_enabled or not settings.s3_private_bucket:
        raise RuntimeError("Enable storage and configure the private bucket first")
    origins = settings.cors_origins
    if not origins or "*" in origins:
        raise RuntimeError("Configure explicit frontend CORS_ORIGINS first")
    backend = S3ObjectStorageBackend(settings)
    bucket = settings.s3_private_bucket
    try:
        try:
            response = await asyncio.to_thread(
                backend.internal.get_bucket_cors, Bucket=bucket
            )
            existing = response.get("CORSRules", [])
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") != "NoSuchCORSConfiguration":
                raise
            existing = []
        rule = {
            "ID": "vmis-browser-uploads",
            "AllowedOrigins": origins,
            "AllowedMethods": ["PUT", "GET", "HEAD"],
            "AllowedHeaders": [
                "Content-Type",
                "x-amz-meta-file-id",
                "x-amz-server-side-encryption",
            ],
            "ExposeHeaders": ["ETag", "Content-Disposition", "Content-Length"],
            "MaxAgeSeconds": 300,
        }
        rules = [entry for entry in existing if entry.get("ID") != rule["ID"]]
        rules.append(rule)
        print(
            json.dumps({"current_rules": existing, "proposed_rules": rules}, indent=2)
        )
        if apply:
            await asyncio.to_thread(
                backend.internal.put_bucket_cors,
                Bucket=bucket,
                CORSConfiguration={"CORSRules": rules},
            )
            verified = await asyncio.to_thread(
                backend.internal.get_bucket_cors, Bucket=bucket
            )
            if rule not in verified.get("CORSRules", []):
                raise RuntimeError(
                    "The storage service did not retain the requested CORS rule"
                )
            print("Private bucket CORS rule applied and verified.")
        else:
            print("Read-only check. Pass --apply to save the proposed rules.")
    finally:
        await backend.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(configure(args.apply))
    except (
        BotoCoreError,
        ClientError,
        ObjectStorageError,
        RuntimeError,
        ValueError,
        OSError,
    ) as error:
        # SDK exceptions may include request details; do not print signed URLs or keys.
        code = getattr(error, "response", {}).get("Error", {}).get("Code")
        parser.exit(
            1, f"Storage CORS configuration failed ({code or type(error).__name__}).\n"
        )


if __name__ == "__main__":
    main()
