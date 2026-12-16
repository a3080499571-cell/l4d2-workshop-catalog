#!/usr/bin/env python3
"""Sign a static catalog manifest with ECDSA P-256 (SHA-256).
Usage: python3 sign_catalog.py <catalog.json> <private.pem>
Outputs: <catalog.json>.sig (Base64 DER). Private key must stay offline / out of APK.
"""
import base64, os, subprocess, sys, tempfile

if len(sys.argv) != 3:
    raise SystemExit("usage: sign_catalog.py catalog.json private.pem")
manifest, key = sys.argv[1], sys.argv[2]
if not os.path.isfile(manifest) or not os.path.isfile(key):
    raise SystemExit("missing manifest or private key")
with tempfile.NamedTemporaryFile(delete=False) as tf:
    sigpath = tf.name
try:
    subprocess.check_call(["openssl", "dgst", "-sha256", "-sign", key, "-out", sigpath, manifest])
    with open(sigpath, "rb") as f:
        sig = base64.b64encode(f.read()).decode("ascii")
    with open(manifest + ".sig", "w", encoding="ascii") as f:
        f.write(sig)
    print("signed:", manifest, "->", manifest + ".sig")
finally:
    try: os.unlink(sigpath)
    except OSError: pass
