from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "deploy"


def test_dovecot_requires_tls_and_uses_only_imaps_for_client_access():
    config = (DEPLOY / "dovecot" / "dovecot.conf").read_text()
    assert "ssl = required" in config
    assert "ssl_min_protocol = TLSv1.2" in config
    assert "port = 993" in config
    assert "disable_plaintext_auth = yes" in config
    assert "port = 143" not in config


def test_dovecot_uses_tenant_scoped_sha512_crypt_database_queries():
    sql = (DEPLOY / "dovecot" / "dovecot-sql.conf.ext").read_text()
    assert "default_pass_scheme = SHA512-CRYPT" in sql
    assert "b.password_hash AS password" in sql
    assert "b.tenant_id=d.tenant_id" in sql
    assert "b.status='active'" in sql
    assert "d.status IN ('verified','active')" in sql
    assert "b.quota_bytes" in sql


def test_dovecot_exposes_internal_lmtp_and_sasl_endpoints():
    config = (DEPLOY / "dovecot" / "dovecot.conf").read_text()
    assert "port = 24" in config
    assert "port = 12345" in config
    assert "listen = *" in config


def test_compose_dovecot_is_mail_profile_only_and_not_publicly_published():
    compose = (DEPLOY / "compose.yaml").read_text()
    block = compose.split("\n  dovecot:\n", 1)[1].split("\n  notification-worker:\n", 1)[0]
    assert 'profiles: ["mail"]' in block
    assert "picho_mail_queue:/var/spool/postfix" not in block
    assert "picho_mail_vmail:/var/mail/vhosts" in block
    assert "picho_mail" in block and "picho_data" in block
    assert "\n    ports:" not in block
    assert 'expose:' in block and '"993"' in block and '"24"' in block
