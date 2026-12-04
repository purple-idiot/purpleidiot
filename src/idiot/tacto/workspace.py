"""Filesystem-backed TACTO product workspaces."""
import json
import os
import tempfile
from pathlib import Path

from .models import Product

_SCHEMA_VERSION = 1


def _atomic_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
        dir=str(path.parent), prefix="." + path.name + ".", suffix=".tmp", delete=False)
    temporary = Path(handle.name)
    try:
        with handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(temporary), str(path))
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


class TactoWorkspace:
    """Local workspace with a manifest and one JSON file per product."""

    def __init__(self, root_path):
        if not isinstance(root_path, (str, os.PathLike)):
            raise TypeError("root_path must be a filesystem path")
        self.root_path = Path(root_path).expanduser().resolve()
        self.products_path = self.root_path / "products"
        self.manifest_path = self.root_path / "workspace.json"

    @classmethod
    def create(cls, root_path):
        workspace = cls(root_path)
        root = workspace.root_path
        if root.exists():
            if not root.is_dir():
                raise NotADirectoryError(str(root))
            if any(root.iterdir()):
                raise FileExistsError("workspace directory must be empty before creation")
        root.mkdir(parents=True, exist_ok=True)
        workspace.products_path.mkdir()
        _atomic_write(workspace.manifest_path, json.dumps({
            "workspace_schema_version": _SCHEMA_VERSION,
            "workspace_type": "tacto", "products_directory": "products"
        }, indent=2, sort_keys=True) + "\n")
        return workspace

    @classmethod
    def open(cls, root_path):
        workspace = cls(root_path)
        if not workspace.manifest_path.is_file() or not workspace.products_path.is_dir():
            raise FileNotFoundError("directory is not a TACTO workspace")
        try:
            manifest = json.loads(workspace.manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("invalid TACTO workspace manifest") from exc
        if (not isinstance(manifest, dict)
            or type(manifest.get("workspace_schema_version")) is not int
            or manifest.get("workspace_schema_version") != _SCHEMA_VERSION
            or manifest.get("workspace_type") != "tacto"
            or manifest.get("products_directory") != "products"):
            raise ValueError("unsupported TACTO workspace manifest")
        return workspace

    def _product_path(self, product_id):
        if not isinstance(product_id, str) or len(product_id) != 32 or any(c not in "0123456789abcdef" for c in product_id):
            raise ValueError("invalid product ID")
        path = self.products_path / (product_id + ".json")
        if path.parent.resolve() != self.products_path.resolve():
            raise ValueError("product path escapes workspace")
        return path

    def save_product(self, product):
        if not isinstance(product, Product):
            raise TypeError("product must be a Product")
        TactoWorkspace.open(self.root_path)
        _atomic_write(self._product_path(product.product_id),
            json.dumps(product.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        return product

    def load_product(self, product_id):
        path = self._product_path(product_id)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise
        except (OSError, ValueError) as exc:
            raise ValueError("invalid TACTO product document") from exc
        product = Product.from_dict(data)
        if product.product_id != product_id:
            raise ValueError("product document ID does not match its filename")
        return product

    def list_products(self):
        TactoWorkspace.open(self.root_path)
        return [self.load_product(path.stem) for path in sorted(self.products_path.glob("*.json"))]
