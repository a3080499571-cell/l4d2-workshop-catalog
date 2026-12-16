#!/usr/bin/env python3
"""Verify a Base64 DER ECDSA signature for a catalog manifest using openssl.
Usage: verify_catalog_signature.py <manifest> <signature.sig> <public.pem>
"""
import base64, os, subprocess, sys, tempfile
if len(sys.argv) != 4:
    raise SystemExit("usage: verify_catalog_signature.py manifest sig public.pem")
manifest, sigfile, pub = sys.argv[1], sys.argv[2], sys.argv[3]
with tempfile.NamedTemporaryFile(delete=False) as tf:
    der_path = tf.name
try:
    with open(sigfile, "r", encoding="ascii") as f:
        raw = base64.b64decode(f.read().strip())
    with open(der_path, "wb") as f:
        f.write(raw)
    r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", pub, "-signature", der_path, manifest],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(r.stdout.decode("utf-8", "replace"))
    sys.exit(r.returncode)
finally:
    try: os.unlink(der_path)
    except OSError: pass
