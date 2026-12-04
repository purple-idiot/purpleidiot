"""Application-facing TACTO product-definition service."""
from .models import Product, ProductRequirement, ProductSpecification
from .workspace import TactoWorkspace


class TactoService:
    """Runtime-bound facade for TACTO product-definition workflows."""
    def __init__(self):
        self._runtime = None

    @property
    def runtime(self):
        return self._runtime

    @property
    def initialized(self):
        return self._runtime is not None

    def bind_runtime(self, runtime):
        if runtime is None:
            raise TypeError("runtime must not be None")
        if self._runtime is not None and self._runtime is not runtime:
            raise RuntimeError("TACTO service is already bound to another runtime")
        self._runtime = runtime
        return self

    def unbind_runtime(self):
        self._runtime = None
        return self

    @staticmethod
    def create_product(name, product_type, *, description="", family=""):
        return Product(name=name, product_type=product_type, description=description, family=family)

    @staticmethod
    def create_requirement(title, statement, *, category="functional", priority="medium",
                           status="proposed", verification_method="not_set", source=""):
        return ProductRequirement(title=title, statement=statement, category=category,
            priority=priority, status=status, verification_method=verification_method, source=source)

    @staticmethod
    def create_specification(key, value, *, unit="", category="general", notes=""):
        return ProductSpecification(key=key, value=value, unit=unit, category=category, notes=notes)

    @staticmethod
    def create_workspace(root_path):
        return TactoWorkspace.create(root_path)

    @staticmethod
    def open_workspace(root_path):
        return TactoWorkspace.open(root_path)

    @staticmethod
    def save_product(workspace, product):
        if not isinstance(workspace, TactoWorkspace):
            raise TypeError("workspace must be a TactoWorkspace")
        return workspace.save_product(product)

    @staticmethod
    def load_product(workspace, product_id):
        if not isinstance(workspace, TactoWorkspace):
            raise TypeError("workspace must be a TactoWorkspace")
        return workspace.load_product(product_id)

    @staticmethod
    def list_products(workspace):
        if not isinstance(workspace, TactoWorkspace):
            raise TypeError("workspace must be a TactoWorkspace")
        return workspace.list_products()
