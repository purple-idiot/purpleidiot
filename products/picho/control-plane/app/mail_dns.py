"""Mail-domain ownership verification and DNS readiness checks."""
from __future__ import annotations
import os, secrets, base64, json
from uuid import UUID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import dns.resolver
from fastapi import APIRouter, Depends, HTTPException
from app.mail_admin import connect, customer, enqueue_provisioning, audit

router=APIRouter(tags=["mail dns"])

def dkim_txt_matches(record, expected_public_key):
    tags={}
    for item in record.strip('"').split(";"):
        if "=" in item:
            key,value=item.split("=",1)
            tags[key.strip().lower()]=value.strip().replace(" ","")
    return tags.get("v","").upper()=="DKIM1" and bool(expected_public_key) and tags.get("p","")==expected_public_key


def txt_values(name):
    try:
        answers=dns.resolver.resolve(name,"TXT",lifetime=5)
        return [b"".join(item.strings).decode("utf-8","replace") for item in answers]
    except (dns.resolver.NXDOMAIN,dns.resolver.NoAnswer,dns.resolver.NoNameservers,
            dns.exception.Timeout,dns.resolver.LifetimeTimeout):
        return []

@router.post("/api/v1/customer/mail/domains/{domain_id}/dns/challenge")
def create_mail_dns_challenge(domain_id:UUID,who=Depends(customer)):
    token=secrets.token_urlsafe(32)
    with connect() as db:
        with db.cursor() as cur:
            cur.execute("""UPDATE picho_mail_domains SET verification_token=%s,verification_expires_at=NOW()+INTERVAL '24 hours',dns_status='pending',
                dns_checked_at=NULL,dns_report='{}'::jsonb,updated_at=NOW()
                WHERE id=%s AND tenant_id=%s RETURNING domain_name""",
                (token,domain_id,who["tenant_id"]))
            row=cur.fetchone()
            if not row: raise HTTPException(404,"mail_domain_not_found")
            audit(cur,who,"domain_verification_challenge",domain_id)
    hostname=row["domain_name"]
    return {"status":"pending","record_type":"TXT",
            "record_name":"_picho-mail-verification."+hostname,
            "record_value":"picho-mail-verification="+token}

@router.post("/api/v1/customer/mail/domains/{domain_id}/dns/verify")
def verify_mail_domain(domain_id:UUID,who=Depends(customer)):
    with connect() as db:
        with db.cursor() as cur:
            cur.execute("SELECT domain_name,verification_token,verification_expires_at FROM picho_mail_domains WHERE id=%s AND tenant_id=%s",
                        (domain_id,who["tenant_id"]))
            row=cur.fetchone()
            if not row: raise HTTPException(404,"mail_domain_not_found")
            if not row["verification_token"]:
                raise HTTPException(409,"mail_dns_challenge_not_created")
            if not row["verification_expires_at"] or row["verification_expires_at"] < __import__("datetime").datetime.now(__import__("datetime").timezone.utc):
                raise HTTPException(409,"mail_dns_challenge_expired")
            values=txt_values("_picho-mail-verification."+row["domain_name"])
            expected="picho-mail-verification="+row["verification_token"]
            if expected not in values:
                return {"status":"pending","verified":False,"record_name":"_picho-mail-verification."+row["domain_name"]}
            cur.execute("""UPDATE picho_mail_domains SET status='verified',verification_token=NULL,verification_expires_at=NULL,
                dns_status='unchecked',dns_checked_at=NULL,updated_at=NOW()
                WHERE id=%s AND tenant_id=%s RETURNING id,domain_name,status""",
                (domain_id,who["tenant_id"]))
            verified=cur.fetchone()
            audit(cur,who,"domain_verified",domain_id)
            return {"status":verified["status"],"verified":True,"domain_name":verified["domain_name"]}

@router.get("/api/v1/customer/mail/domains/{domain_id}/dns/status")
def mail_dns_status(domain_id:UUID,who=Depends(customer)):
    with connect() as db:
        with db.cursor() as cur:
            cur.execute("SELECT domain_name,status,dkim_selector,dkim_public_key FROM picho_mail_domains WHERE id=%s AND tenant_id=%s",
                        (domain_id,who["tenant_id"]))
            domain=cur.fetchone()
            if not domain: raise HTTPException(404,"mail_domain_not_found")
    name=domain["domain_name"]
    mx_values=[]
    try:
        mx_values=[str(x.exchange).rstrip(".").lower() for x in dns.resolver.resolve(name,"MX",lifetime=5)]
    except (dns.exception.DNSException, OSError):
        pass
    spf=[x for x in txt_values(name) if x.lower().startswith("v=spf1")]
    dmarc=[x for x in txt_values("_dmarc."+name) if x.lower().startswith("v=dmarc1")]
    selector=domain["dkim_selector"] or os.getenv("PICHO_MAIL_DKIM_SELECTOR","picho")
    dkim_records=txt_values(selector+"._domainkey."+name)
    expected_public_key=(domain["dkim_public_key"] or "").replace(" ","")
    dkim=[x for x in dkim_records if dkim_txt_matches(x,expected_public_key)]
    expected=(os.getenv("PICHO_MAIL_HOSTNAME","").rstrip(".").lower() if os.getenv("PICHO_MAIL_SERVICE_ENABLED","false").lower()=="true" else "")
    checks={
        "ownership":{"ok":domain["status"] in ("verified","active"),"detail":"Domain ownership TXT challenge"},
        "mx":{"ok":bool(expected and expected in mx_values),"expected":expected or None,"observed":mx_values},
        "spf":{"ok":bool(spf),"observed":spf},
        "dkim":{"ok":bool(dkim),"selector":selector,"observed":dkim},
        "dmarc":{"ok":bool(dmarc),"observed":dmarc},
    }
    ready=all(x["ok"] for x in checks.values())
    with connect() as db:
        with db.cursor() as cur:
            cur.execute("""UPDATE picho_mail_domains SET dns_status=%s,dns_checked_at=NOW(),
                dns_report=%s::jsonb,updated_at=NOW() WHERE id=%s AND tenant_id=%s""",
                ("verified" if ready else "degraded",__import__("json").dumps(checks),domain_id,who["tenant_id"]))
    return {"domain":name,"status":"ready" if ready else "incomplete","checks":checks}

def _dkim_encryption_key():
    encoded=os.getenv("PICHO_MAIL_DKIM_ENCRYPTION_KEY","")
    try:
        key=base64.urlsafe_b64decode(encoded+"="*((4-len(encoded)%4)%4))
    except Exception as exc:
        raise HTTPException(503,"mail_dkim_encryption_key_invalid") from exc
    if len(key)!=32:
        raise HTTPException(503,"mail_dkim_encryption_key_not_configured")
    return key

@router.post("/api/v1/customer/mail/domains/{domain_id}/dkim")
def create_mail_dkim_key(domain_id:UUID,who=Depends(customer)):
    key=_dkim_encryption_key()
    selector=os.getenv("PICHO_MAIL_DKIM_SELECTOR","picho")
    if not selector or len(selector)>63 or not selector.replace("-","").isalnum():
        raise HTTPException(503,"mail_dkim_selector_invalid")
    with connect() as db:
        with db.cursor() as cur:
            cur.execute("""SELECT domain_name,dkim_selector,dkim_public_key,dkim_status
                FROM picho_mail_domains WHERE id=%s AND tenant_id=%s FOR UPDATE""",
                (domain_id,who["tenant_id"]))
            domain=cur.fetchone()
            if not domain: raise HTTPException(404,"mail_domain_not_found")
            if domain["dkim_public_key"]:
                return {"status":domain["dkim_status"],"selector":domain["dkim_selector"],
                    "record_name":domain["dkim_selector"]+"._domainkey."+domain["domain_name"],
                    "record_value":"v=DKIM1; k=rsa; p="+domain["dkim_public_key"]}
            private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
            private_pem=private.private_bytes(serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,serialization.NoEncryption())
            public_der=private.public_key().public_bytes(serialization.Encoding.DER,
                serialization.PublicFormat.PKCS1)
            public_key=base64.b64encode(public_der).decode("ascii")
            nonce=secrets.token_bytes(12)
            ciphertext=AESGCM(key).encrypt(nonce,private_pem,domain["domain_name"].encode())
            nonce_b64=base64.b64encode(nonce).decode("ascii")
            ciphertext_b64=base64.b64encode(ciphertext).decode("ascii")
            cur.execute("""UPDATE picho_mail_domains SET dkim_selector=%s,dkim_public_key=%s,
                dkim_private_key_nonce=%s,dkim_private_key_ciphertext=%s,dkim_status='queued',
                updated_at=NOW() WHERE id=%s AND tenant_id=%s""",
                (selector,public_key,nonce_b64,ciphertext_b64,domain_id,who["tenant_id"]))
            audit(cur,who,"domain_dkim_key_generated",domain_id,{"selector":selector})
            enqueue_provisioning(cur,who["tenant_id"],"domain_dkim_configure",domain_id,{
                "domain_name":domain["domain_name"],"selector":selector,
                "public_key":public_key,"private_key_nonce":nonce_b64,
                "private_key_ciphertext":ciphertext_b64})
    return {"status":"queued","selector":selector,
        "record_name":selector+"._domainkey."+domain["domain_name"],
        "record_value":"v=DKIM1; k=rsa; p="+public_key}
