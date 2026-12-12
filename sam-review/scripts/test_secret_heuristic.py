#!/usr/bin/env python3
"""Guard the secret heuristic against human-readable false positives."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def load():
    path = Path(__file__).with_name("build_review_bundle.py")
    spec = importlib.util.spec_from_file_location("build_review_bundle", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def main() -> int:
    bundle = load()
    cases = [
        ("error copy is not a secret", "EXTERNAL_OAUTH_INVALID_TOKEN: 'The access token is not valid',", False),
        ("invalid token fixture is not a secret", "const invalidToken = 'invalid.token.format';", False),
        ("placeholder API key is not a secret", 'API_KEY: "example-key-not-a-real-secret"', False),
        ("a real-looking API key is a secret", 'API_KEY: "aB3dE5gH7jK9mN1pQ2rS4tU6"', True),
        ("a real-looking password is a secret", "password = 'hunter2hunter2hunter2'", True),
        ("a private key block is a secret", "-----BEGIN OPENSSH PRIVATE KEY-----", True),
        ("a Terraform variable reference is not a secret", "password = var.grafana_admin_password_ssm_name", False),
        ("an SSM parameter name is not a secret", 'api_key = var.grafana_alert_webhook_api_key_ssm_name', False),
        ("a config reference is not a secret", "token = config.ZITADEL_IMPERSONATION_CLIENT_ID", False),
        ("an env reference is not a secret", 'Token = "$GRAFANA_SENTRY_AUTH_TOKEN"', False),
        ("a URL with placeholder credentials is not a secret", "https://example-user:example-pass@host/x", False),
        ("a URL with non-placeholder credentials is a secret", "https://svc:hunter2hunter2@host/x", True),
    ]
    failures = 0
    for name, text, expected in cases:
        actual = bundle.secret_like(text)
        status = "ok" if actual == expected else "FAIL"
        if actual != expected:
            failures += 1
        print(f"{status}: {name}: expected={expected} actual={actual}")
    if failures:
        print(f"{failures} case(s) failed")
        return 1
    print("all cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
