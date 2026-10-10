import asyncio
import ipaddress
import ssl
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from test_email_delivery import config

from app.integrations.email.base import EmailDeliveryError
from app.integrations.email.smtp import SMTPTransport


@pytest.mark.asyncio
async def test_actual_tls_smtp_auth_mime_and_connection_reuse(tmp_path, monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "VMIS local test")])
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(UTC) - timedelta(minutes=1))
        .not_valid_after(datetime.now(UTC) + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
            ),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    cert_file, key_file = tmp_path / "cert.pem", tmp_path / "key.pem"
    cert_file.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(cert_file, key_file)
    client_context = ssl.create_default_context(cafile=str(cert_file))
    monkeypatch.setattr(
        "app.integrations.email.smtp.ssl.create_default_context", lambda: client_context
    )
    messages, connections = [], []

    async def session(reader, writer):
        connections.append(writer)
        writer.write(b"220 localhost SMTP test\r\n")
        await writer.drain()
        try:
            while line := await reader.readline():
                command = line.decode().strip().upper()
                if command.startswith("EHLO"):
                    writer.write(b"250-localhost\r\n250 AUTH PLAIN LOGIN\r\n")
                elif command.startswith("AUTH"):
                    writer.write(b"235 Authentication accepted\r\n")
                elif command == "DATA":
                    writer.write(b"354 Send message\r\n")
                    await writer.drain()
                    body = bytearray()
                    while (chunk := await reader.readline()) != b".\r\n":
                        if not chunk:
                            return
                        body.extend(chunk)
                    messages.append(bytes(body))
                    writer.write(b"250 Accepted\r\n")
                elif command == "QUIT":
                    writer.write(b"221 Bye\r\n")
                    break
                else:
                    writer.write(b"250 OK\r\n")
                await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_server(session, "127.0.0.1", 0, ssl=server_context)
    port = server.sockets[0].getsockname()[1]
    settings = config(
        email_enabled=True,
        email_smtp_host="127.0.0.1",
        email_smtp_port=port,
        email_smtp_security="TLS",
        email_smtp_username="sender@example.com",
        email_smtp_password="synthetic-password",
        email_from_address="sender@example.com",
        email_worker_concurrency=1,
    )
    transport = SMTPTransport(settings)
    try:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = (
            "sender@example.com",
            "receiver@example.com",
            "Synthetic TLS test",
        )
        message.set_content("Test only")
        message.add_alternative("<p>Test only</p>", subtype="html")
        await transport.send(message)
        await transport.send(message)
        assert len(messages) == 2 and len(connections) == 1
        assert b"multipart/alternative" in messages[0]
        assert b"synthetic-password" not in messages[0]
    finally:
        await transport.close()
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_gmail_starttls_is_mandatory_and_auth_error_sanitized(monkeypatch):
    from aiosmtplib.errors import SMTPAuthenticationError

    parameters = []

    class RejectedSMTP:
        is_connected = False

        def __init__(self, **kwargs):
            parameters.append(kwargs)

        async def connect(self):
            raise SMTPAuthenticationError(
                535, "synthetic-password and recipient@example.com"
            )

        def close(self):
            pass

    monkeypatch.setattr("app.integrations.email.smtp.SMTP", RejectedSMTP)
    settings = config(
        email_enabled=True,
        email_smtp_username="sender@gmail.com",
        email_smtp_password="synthetic-password",
        email_from_address="sender@gmail.com",
    )
    sender = SMTPTransport(settings)
    try:
        with pytest.raises(EmailDeliveryError) as caught:
            await sender.send(EmailMessage())
        assert caught.value.code == "SMTP_AUTH_ERROR" and not caught.value.retryable
        assert "synthetic-password" not in str(caught.value)
        assert parameters[0]["start_tls"] is True
        assert parameters[0]["use_tls"] is False
        assert parameters[0]["validate_certs"] is True
    finally:
        await sender.close()
