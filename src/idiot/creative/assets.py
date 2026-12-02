from dataclasses import dataclass
from typing import Optional, Tuple

from .models import AssetAssociation, AssetTargetType, CreativeProject, MediaAsset


@dataclass(frozen=True)
class AssetIssue:
    """A deterministic, non-mutating asset-library integrity finding."""

    code: str
    message: str
    asset_id: Optional[str] = None
    association_id: Optional[str] = None
    target_id: Optional[str] = None

    def __post_init__(self):
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("asset issue code must be non-empty")
        if not isinstance(self.message, str) or not self.message.strip():
            raise ValueError("asset issue message must be non-empty")


def _non_empty_string(value):
    return isinstance(value, str) and bool(value.strip())


def validate_assets(project: CreativeProject) -> Tuple[AssetIssue, ...]:
    """Return stable asset and association integrity findings without mutation."""
    if not isinstance(project, CreativeProject):
        raise TypeError("project must be a CreativeProject instance")

    issues = []
    asset_ids = set()
    for asset in tuple(project.assets):
        if not isinstance(asset, MediaAsset):
            issues.append(AssetIssue(
                code="invalid_asset_record",
                message="Project contains a malformed media asset record.",
            ))
            continue
        asset_id = asset.asset_id if _non_empty_string(asset.asset_id) else None
        if asset_id is None or not _non_empty_string(asset.display_name):
            issues.append(AssetIssue(
                code="invalid_asset_record",
                message="A media asset has an invalid ID or display name.",
                asset_id=asset_id,
            ))
            continue
        if asset_id in asset_ids:
            issues.append(AssetIssue(
                code="duplicate_asset_id",
                message="Project contains duplicate media asset IDs.",
                asset_id=asset_id,
            ))
        else:
            asset_ids.add(asset_id)

    association_ids = set()
    association_keys = set()
    for association in tuple(project.asset_associations):
        if not isinstance(association, AssetAssociation):
            issues.append(AssetIssue(
                code="invalid_asset_association",
                message="Project contains a malformed asset association.",
            ))
            continue
        association_id = (
            association.association_id
            if _non_empty_string(association.association_id)
            else None
        )
        asset_id = association.asset_id if _non_empty_string(association.asset_id) else None
        target_id = association.target_id if _non_empty_string(association.target_id) else None
        if association_id is None or asset_id is None or target_id is None:
            issues.append(AssetIssue(
                code="invalid_asset_association",
                message="An asset association has an invalid ID or reference.",
                asset_id=asset_id,
                association_id=association_id,
                target_id=target_id,
            ))
            continue
        if association_id in association_ids:
            issues.append(AssetIssue(
                code="duplicate_asset_association_id",
                message="Project contains duplicate asset association IDs.",
                asset_id=asset_id,
                association_id=association_id,
                target_id=target_id,
            ))
        else:
            association_ids.add(association_id)
        if asset_id not in asset_ids:
            issues.append(AssetIssue(
                code="dangling_asset_reference",
                message="An asset association references an asset outside the project.",
                asset_id=asset_id,
                association_id=association_id,
                target_id=target_id,
            ))
        target_type = association.target_type
        if not isinstance(target_type, AssetTargetType) or not project._asset_target_exists(
            target_type, target_id
        ):
            issues.append(AssetIssue(
                code="dangling_asset_target",
                message="An asset association references a target outside the project.",
                asset_id=asset_id,
                association_id=association_id,
                target_id=target_id,
            ))
        key = (asset_id, target_type, target_id, association.purpose)
        if key in association_keys:
            issues.append(AssetIssue(
                code="duplicate_asset_association",
                message="Project contains duplicate asset associations.",
                asset_id=asset_id,
                association_id=association_id,
                target_id=target_id,
            ))
        else:
            association_keys.add(key)

    return tuple(sorted(
        issues,
        key=lambda issue: (
            issue.code,
            issue.asset_id or "",
            issue.association_id or "",
            issue.target_id or "",
            issue.message,
        ),
    ))
