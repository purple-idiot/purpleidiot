"""Operator CLI for explicit UEIF provider lifecycle actions."""
import argparse
import os
import sys

from .audit import JsonlInstallAuditStore
from .lifecycle import ProviderLifecycleService


def _is_admin():
    geteuid = getattr(os, "geteuid", None)
    return bool(callable(geteuid) and geteuid() == 0)


def _interactive_authorizer(plan):
    if not getattr(sys.stdin, "isatty", lambda: False)():
        return False
    expected = "{}@{}".format(plan.provider_id, plan.package_version)
    print("This will install the pinned system package: {}".format(expected))
    print("No sudo escalation or repository changes will be attempted.")
    try:
        entered = input("Type {} to authorize: ".format(expected))
    except (EOFError, KeyboardInterrupt):
        return False
    return entered == expected


def _write_json(value, output):
    import json
    output.write(json.dumps(value, indent=2, sort_keys=True) + "\n")


def build_parser():
    parser = argparse.ArgumentParser(prog="idiot-eda")
    commands = parser.add_subparsers(dest="command", required=True)
    providers = commands.add_parser("providers", help="list trusted provider manifests and status")
    providers.add_argument("action", choices=("list",))
    doctor = commands.add_parser("doctor", help="run fixed provider version probes")
    doctor.add_argument("provider", nargs="?")
    plan = commands.add_parser("plan-install", help="create a read-only pinned install plan")
    plan.add_argument("provider")
    plan.add_argument("--version")
    install = commands.add_parser("install", help="explicitly install a previously planned provider")
    install.add_argument("provider")
    install.add_argument("--version")
    commands.add_parser("audit", help="show digest-verified provider installation audit records")
    return parser


def main(argv=None, service=None, output=None):
    output = sys.stdout if output is None else output
    args = build_parser().parse_args(argv)
    service = service or ProviderLifecycleService(
        authorize_install=_interactive_authorizer,
        is_admin=_is_admin,
        audit_store=JsonlInstallAuditStore(JsonlInstallAuditStore.default_path()),
    )
    if args.command == "providers":
        _write_json(service.list_providers(), output)
        return 0
    if args.command == "doctor":
        if args.provider:
            _write_json(service.verify_provider(args.provider), output)
        else:
            _write_json(service.list_providers(), output)
        return 0
    if args.command == "plan-install":
        _write_json(service.plan_install(args.provider, version=args.version), output)
        return 0
    if args.command == "audit":
        _write_json(service.read_install_audit(), output)
        return 0
    if args.command == "install":
        plan = service.plan_install(args.provider, version=args.version)
        _write_json({"plan": plan}, output)
        if plan.get("status") != "ready":
            return 2
        result = service.request_install(plan["plan_id"])
        _write_json({"result": result}, output)
        return 0 if result.get("status") == "installed_unverified" else 3
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
