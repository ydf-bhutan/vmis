# Certificate signing key setup

This guide configures the key VMIS uses to sign immutable event and badge certificate records. The private key must stay private. Do not commit it, upload it to the repository, or share its contents in chat. For production, use the deployment's secret manager instead of a local `.env` file.

This key signs certificate data; it does not apply an X.509/PAdES signature to the rendered PDF.

## Generate a local Ed25519 key on Windows

Run these steps in PowerShell from the repository's `server/` directory. VMIS already depends on Python's `cryptography` package, so OpenSSL does not need to be installed.

1. Paste this block into PowerShell. It prompts for a passphrase twice without displaying it, then writes an encrypted key outside the repository at `%USERPROFILE%\vmis-secrets\certificate-signing-private.pem`.

   ```powershell
   @'
   from getpass import getpass
   from pathlib import Path
   from cryptography.hazmat.primitives import serialization
   from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

   passphrase = getpass("Create a key passphrase: ")
   if not passphrase:
       raise SystemExit("Passphrase cannot be empty.")
   if passphrase != getpass("Confirm the passphrase: "):
       raise SystemExit("Passphrases did not match; no key was created.")

   key = Ed25519PrivateKey.generate()
   pem = key.private_bytes(
       serialization.Encoding.PEM,
       serialization.PrivateFormat.PKCS8,
       serialization.BestAvailableEncryption(passphrase.encode("utf-8")),
   )
   output = Path.home() / "vmis-secrets" / "certificate-signing-private.pem"
   output.parent.mkdir(parents=True, exist_ok=True)
   output.write_bytes(pem)
   print(f"Created encrypted Ed25519 key: {output}")
   '@ | uv run python -
   ```

2. Keep the passphrase. VMIS needs it to read the encrypted key. The generated PEM is a text file with `BEGIN ENCRYPTED PRIVATE KEY` and `END ENCRYPTED PRIVATE KEY` lines around the key data.

If you already generated a key elsewhere, use that file path in the next step instead. Keep it outside the repository.

## Configure the API and issuance worker

1. Edit `server/.env`, not `server/.env.example`. Add or update these settings:

   ```dotenv
   CERTIFICATE_SIGNING_PRIVATE_KEY_PEM="-----BEGIN ENCRYPTED PRIVATE KEY-----\nPASTE_THE_KEY_BODY_HERE\n-----END ENCRYPTED PRIVATE KEY-----"
   CERTIFICATE_SIGNING_PRIVATE_KEY_PASSPHRASE="THE_PASSPHRASE_YOU_CREATED"
   CERTIFICATE_SIGNING_TRUSTED_PUBLIC_KEYS_PEM=[]
   ```

2. Replace the example key text with the full contents of your PEM file, including both boundary lines. Keep the entire PEM value on **one physical `.env` line**. Put the literal characters `\n` between the PEM lines (backslash followed by `n`); do not paste actual line breaks inside the setting. Replace the passphrase example with the exact passphrase used when generating the key.

3. Leave `CERTIFICATE_SIGNING_TRUSTED_PUBLIC_KEYS_PEM=[]` for the first key. It is used to trust older public keys after a key rotation.

4. Save `.env`. Never put the private key or passphrase in `.env.example`, documentation, source control, or a support message.

## Check the configuration and issue certificates

From `server/`, run this check. It reports readiness without printing the private key or passphrase:

```powershell
uv run python -c "from app.modules.events.services.certificate_signing import configured_key_id; print('Signing key is ready.' if configured_key_id() else 'Signing key is missing or invalid.')"
```

If it reports that the key is ready, restart the API so it reloads `.env`:

```powershell
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the notification reconciliation worker and scheduler. The worker generates certificates after an administrator approves an event request or a volunteer earns a certificate-enabled badge. If event generation needs attention, restore the signing or PDF runtime configuration and select **Retry issuance** on that approved request. Badge certificate generation retries automatically.

## Troubleshooting

- **`python-dotenv could not parse statement starting at line N`:** Inspect that line locally. The PEM may have been pasted across several physical lines or a quote may be missing. Make the PEM setting one physical line with literal `\n` separators, and remove any leftover PEM continuation lines. Do not send the line or key contents to anyone.
- **`Signing key is missing or invalid`:** Confirm the setting name is exact, `.env` is saved in `server/`, the PEM includes both boundary lines, and the passphrase matches.
- **`The certificate signing key is invalid`:** The passphrase may be wrong, or the PEM may be damaged. Correct the local `.env` value; never paste the key into an issue or chat.
- **Issuance still needs attention:** Restart the worker after changing its configuration, then rerun the readiness command in the worker environment.

## References

- [VMIS deployment guide](../../../docs/DEPLOYMENT.md)
- [Cryptography Ed25519 documentation](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/)
- [Cryptography key serialization documentation](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/serialization/)

## Development integration

Public verification exposes certificate validity and allowlisted certificate
facts. CID matching requires authenticated event-management access and is absent
from the public verification form. CID comparison values use HMAC-SHA256 with
the configured JWT secret; rotating that secret invalidates CID comparisons for
older certificates but does not invalidate their signed snapshots. Preserve the
secret or reissue certificates if identity comparisons must survive rotation.

Development uses event migration IDs suffixed `_event`, joined at 0094 and
strengthened with registration identity constraints at 0095. The application
database is not upgraded by integration tests. Chromium PDF rendering and
LibreOffice conversion still require their production runtimes.
