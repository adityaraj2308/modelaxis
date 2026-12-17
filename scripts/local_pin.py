"""Read the key pin only after verifying Caddy's local authority and hostname."""

import socket, ssl, base64, hashlib
from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

with socket.create_connection(("127.0.0.1", 20443), timeout=10) as s:
    with ssl.create_default_context(cafile="../root.crt").wrap_socket(
        s, server_hostname="localhost"
    ) as tls:
        key = x509.load_der_x509_certificate(
            tls.getpeercert(binary_form=True)
        ).public_key()
        print(
            base64.b64encode(
                hashlib.sha256(
                    key.public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
                ).digest()
            ).decode()
        )
