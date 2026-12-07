"""Technology-neutral schematic/netlist records.

This module describes logical components, pins, nets and top-level ports. It
does not interpret a PDK, infer electrical rules, generate mask geometry or
claim DRC/LVS/fabrication sign-off.
"""
import hashlib
import json
from dataclasses import dataclass, field


NETLIST_SCHEMA_VERSION = "1.0"
_PIN_DIRECTIONS = frozenset({"input", "output", "inout", "passive"})
_PORT_DIRECTIONS = frozenset({"input", "output", "inout"})


def _non_empty(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _json_mapping(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(label))
    try:
        return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible data".format(label)) from exc


@dataclass(frozen=True)
class NetlistPin:
    """Named logical pin on a technology-neutral component."""

    name: str
    direction: str = "passive"
    signal_type: str = "signal"

    def __post_init__(self):
        object.__setattr__(self, "name", _non_empty(self.name, "pin name"))
        if self.direction not in _PIN_DIRECTIONS:
            raise ValueError("pin direction must be input, output, inout or passive")
        object.__setattr__(self, "signal_type", _non_empty(self.signal_type, "signal_type"))

    def as_dict(self):
        return {
            "name": self.name,
            "direction": self.direction,
            "signal_type": self.signal_type,
        }


@dataclass(frozen=True)
class NetlistComponent:
    """Logical instance with a declared pin interface and user properties."""

    reference: str
    kind: str
    pins: tuple
    properties: dict = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(self, "reference", _non_empty(self.reference, "component reference"))
        object.__setattr__(self, "kind", _non_empty(self.kind, "component kind"))
        pins = tuple(self.pins)
        if any(not isinstance(pin, NetlistPin) for pin in pins):
            raise TypeError("component pins must contain NetlistPin values")
        object.__setattr__(self, "pins", pins)
        object.__setattr__(self, "properties", _json_mapping(self.properties, "component properties"))

    def as_dict(self):
        return {
            "reference": self.reference,
            "kind": self.kind,
            "pins": [pin.as_dict() for pin in sorted(self.pins, key=lambda item: item.name)],
            "properties": self.properties,
        }


@dataclass(frozen=True)
class NetConnection:
    """Reference from one net to a component pin."""

    component: str
    pin: str

    def __post_init__(self):
        object.__setattr__(self, "component", _non_empty(self.component, "connection component"))
        object.__setattr__(self, "pin", _non_empty(self.pin, "connection pin"))

    def as_dict(self):
        return {"component": self.component, "pin": self.pin}


@dataclass(frozen=True)
class NetlistNet:
    """Named logical connection joining component pins and top-level ports."""

    name: str
    connections: tuple
    net_type: str = "signal"

    def __post_init__(self):
        object.__setattr__(self, "name", _non_empty(self.name, "net name"))
        object.__setattr__(self, "net_type", _non_empty(self.net_type, "net_type"))
        connections = tuple(self.connections)
        if any(not isinstance(item, NetConnection) for item in connections):
            raise TypeError("net connections must contain NetConnection values")
        object.__setattr__(self, "connections", connections)

    def as_dict(self):
        return {
            "name": self.name,
            "net_type": self.net_type,
            "connections": [
                item.as_dict()
                for item in sorted(self.connections, key=lambda item: (item.component, item.pin))
            ],
        }


@dataclass(frozen=True)
class NetlistPort:
    """Top-level interface port attached to a named net."""

    name: str
    direction: str
    net_name: str

    def __post_init__(self):
        object.__setattr__(self, "name", _non_empty(self.name, "port name"))
        object.__setattr__(self, "net_name", _non_empty(self.net_name, "port net_name"))
        if self.direction not in _PORT_DIRECTIONS:
            raise ValueError("port direction must be input, output or inout")

    def as_dict(self):
        return {"name": self.name, "direction": self.direction, "net_name": self.net_name}


@dataclass(frozen=True)
class NetlistIssue:
    code: str
    message: str
    objects: tuple = ()

    def as_dict(self):
        return {"code": self.code, "message": self.message, "objects": list(self.objects)}


@dataclass(frozen=True)
class NetlistValidationReport:
    passed: bool
    component_count: int
    net_count: int
    port_count: int
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "component_count": self.component_count,
            "net_count": self.net_count,
            "port_count": self.port_count,
            "errors": [item.as_dict() for item in self.errors],
            "warnings": list(self.warnings),
            "scope": "technology_neutral_logical_connectivity_only",
        }


@dataclass(frozen=True)
class Netlist:
    """Versioned, deterministic logical netlist independent of any PDK."""

    name: str
    components: tuple
    nets: tuple
    ports: tuple = ()
    schema_version: str = NETLIST_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "name", _non_empty(self.name, "netlist name"))
        if self.schema_version != NETLIST_SCHEMA_VERSION:
            raise ValueError("unsupported netlist schema version")
        for field_name, expected_type in (
            ("components", NetlistComponent),
            ("nets", NetlistNet),
            ("ports", NetlistPort),
        ):
            values = tuple(getattr(self, field_name))
            if any(not isinstance(item, expected_type) for item in values):
                raise TypeError("{} must contain {} values".format(field_name, expected_type.__name__))
            object.__setattr__(self, field_name, values)

    def validate(self):
        errors = []
        warnings = []
        components = {}
        for component in self.components:
            if component.reference in components:
                errors.append(NetlistIssue(
                    "duplicate_component", "component reference is duplicated",
                    (component.reference,),
                ))
            else:
                components[component.reference] = component
            pin_names = [pin.name for pin in component.pins]
            for pin_name in sorted({name for name in pin_names if pin_names.count(name) > 1}):
                errors.append(NetlistIssue(
                    "duplicate_pin", "component pin name is duplicated",
                    (component.reference, pin_name),
                ))

        nets_by_name = {}
        for net in self.nets:
            if net.name in nets_by_name:
                errors.append(NetlistIssue(
                    "duplicate_net", "net name is duplicated", (net.name,)
                ))
            else:
                nets_by_name[net.name] = net

        ports_by_name = {}
        ports_per_net = {}
        for port in self.ports:
            if port.name in ports_by_name:
                errors.append(NetlistIssue(
                    "duplicate_port", "top-level port name is duplicated", (port.name,)
                ))
            else:
                ports_by_name[port.name] = port
            if port.net_name not in nets_by_name:
                errors.append(NetlistIssue(
                    "unknown_port_net", "top-level port references an unknown net",
                    (port.name, port.net_name),
                ))
            else:
                ports_per_net[port.net_name] = ports_per_net.get(port.net_name, 0) + 1

        assigned_pins = {}
        for net in self.nets:
            local_endpoints = set()
            valid_connections = 0
            for connection in net.connections:
                endpoint = (connection.component, connection.pin)
                if endpoint in local_endpoints:
                    errors.append(NetlistIssue(
                        "duplicate_connection", "net repeats the same component pin",
                        (net.name, connection.component, connection.pin),
                    ))
                    continue
                local_endpoints.add(endpoint)
                component = components.get(connection.component)
                if component is None:
                    errors.append(NetlistIssue(
                        "unknown_component", "net references an unknown component",
                        (net.name, connection.component),
                    ))
                    continue
                pin_names = [pin.name for pin in component.pins]
                if connection.pin not in pin_names:
                    errors.append(NetlistIssue(
                        "unknown_pin", "net references an unknown component pin",
                        (net.name, connection.component, connection.pin),
                    ))
                    continue
                if endpoint in assigned_pins:
                    errors.append(NetlistIssue(
                        "pin_multiple_nets", "component pin is assigned to more than one net",
                        (connection.component, connection.pin, assigned_pins[endpoint], net.name),
                    ))
                else:
                    assigned_pins[endpoint] = net.name
                valid_connections += 1
            terminals = valid_connections + ports_per_net.get(net.name, 0)
            if terminals < 2:
                errors.append(NetlistIssue(
                    "underconnected_net", "net must connect at least two component pins or top-level ports",
                    (net.name,),
                ))

        if not self.components:
            warnings.append("Netlist contains no component instances.")
        unconnected = []
        for component in self.components:
            for pin in component.pins:
                if (component.reference, pin.name) not in assigned_pins:
                    unconnected.append("{}.{}".format(component.reference, pin.name))
        if unconnected:
            warnings.append("Unconnected component pins: {}".format(", ".join(sorted(unconnected))))
        warnings.append(
            "Validation checks logical references and connectivity only; it does not apply electrical, geometric or PDK design rules."
        )
        return NetlistValidationReport(
            not errors, len(self.components), len(self.nets), len(self.ports),
            tuple(errors), tuple(warnings),
        )

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "name": self.name,
            "components": [
                item.as_dict() for item in sorted(self.components, key=lambda item: item.reference)
            ],
            "nets": [item.as_dict() for item in sorted(self.nets, key=lambda item: item.name)],
            "ports": [item.as_dict() for item in sorted(self.ports, key=lambda item: item.name)],
            "validation": self.validate().as_dict(),
            "scope": "technology_neutral_logical_netlist_not_pdk_or_fabrication_signoff",
        }

    def canonical_json(self):
        return json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False)

    def digest(self):
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    @classmethod
    def from_dict(cls, value):
        if not isinstance(value, dict):
            raise TypeError("netlist document must be a mapping")
        expected = {"schema_version", "name", "components", "nets", "ports"}
        if set(value) != expected:
            raise ValueError("netlist document fields do not match the schema")
        if not all(isinstance(value[key], list) for key in ("components", "nets", "ports")):
            raise TypeError("components, nets and ports must be lists")
        components = []
        for item in value["components"]:
            if not isinstance(item, dict) or set(item) != {"reference", "kind", "pins", "properties"}:
                raise ValueError("serialized component fields do not match the schema")
            if not isinstance(item["pins"], list):
                raise TypeError("serialized component pins must be a list")
            pins = []
            for pin in item["pins"]:
                if not isinstance(pin, dict) or set(pin) != {"name", "direction", "signal_type"}:
                    raise ValueError("serialized pin fields do not match the schema")
                pins.append(NetlistPin(pin["name"], pin["direction"], pin["signal_type"]))
            components.append(NetlistComponent(
                item["reference"], item["kind"], tuple(pins), item["properties"]
            ))
        nets = []
        for item in value["nets"]:
            if not isinstance(item, dict) or set(item) != {"name", "net_type", "connections"}:
                raise ValueError("serialized net fields do not match the schema")
            if not isinstance(item["connections"], list):
                raise TypeError("serialized net connections must be a list")
            connections = []
            for connection in item["connections"]:
                if not isinstance(connection, dict) or set(connection) != {"component", "pin"}:
                    raise ValueError("serialized connection fields do not match the schema")
                connections.append(NetConnection(connection["component"], connection["pin"]))
            nets.append(NetlistNet(item["name"], tuple(connections), item["net_type"]))
        ports = []
        for item in value["ports"]:
            if not isinstance(item, dict) or set(item) != {"name", "direction", "net_name"}:
                raise ValueError("serialized port fields do not match the schema")
            ports.append(NetlistPort(item["name"], item["direction"], item["net_name"]))
        return cls(value["name"], tuple(components), tuple(nets), tuple(ports),
                   value["schema_version"])
