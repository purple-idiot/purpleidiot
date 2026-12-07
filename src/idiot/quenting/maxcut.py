"""MaxCut problem encoding and exact small-instance classical baseline.

Assignment entry q corresponds to Quenting qubit q (least-significant bit).
"""
import math
from dataclasses import dataclass
from .physics import Hamiltonian


@dataclass(frozen=True)
class MaxCutResult:
    """Exact exhaustive MaxCut result for a small weighted undirected graph."""

    vertices: int
    assignment: tuple
    basis_index: int
    cut_value: float
    evaluated_assignments: int


def _normalize_graph(vertices, edges):
    if isinstance(vertices, bool) or not isinstance(vertices, int) or vertices < 1:
        raise ValueError("vertices must be a positive integer")
    if isinstance(edges, (str, bytes)):
        raise TypeError("edges must be an iterable of (u, v) or (u, v, weight)")
    try:
        supplied = tuple(edges)
    except TypeError:
        raise TypeError("edges must be an iterable of (u, v) or (u, v, weight)")
    if not supplied:
        raise ValueError("edges must not be empty")
    normalized = []
    seen = set()
    for edge in supplied:
        if not isinstance(edge, (tuple, list)) or len(edge) not in (2, 3):
            raise ValueError("each edge must contain (u, v) or (u, v, weight)")
        u, v = edge[0], edge[1]
        if (isinstance(u, bool) or not isinstance(u, int)
                or isinstance(v, bool) or not isinstance(v, int)):
            raise TypeError("edge endpoints must be integer vertex indices")
        if not 0 <= u < vertices or not 0 <= v < vertices:
            raise ValueError("edge endpoint is outside the vertex range")
        if u == v:
            raise ValueError("self-loops are not supported")
        weight = 1.0 if len(edge) == 2 else edge[2]
        if (isinstance(weight, bool) or not isinstance(weight, (int, float))
                or not math.isfinite(weight) or weight <= 0):
            raise ValueError("edge weights must be finite positive real numbers")
        pair = (min(u, v), max(u, v))
        if pair in seen:
            raise ValueError("duplicate undirected edges are not supported")
        seen.add(pair)
        normalized.append((pair[0], pair[1], float(weight)))
    return tuple(sorted(normalized))


def maxcut_hamiltonian(vertices, edges):
    """Encode weighted MaxCut as C = sum_e w_e (I - Z_u Z_v) / 2.

    The computational-basis eigenvalue equals the cut weight. This convention
    is compatible with Quenting's q0-least-significant bit ordering and QAOA
    cost evolution. The returned Hamiltonian is a fresh object.
    """
    graph = _normalize_graph(vertices, edges)
    hamiltonian = Hamiltonian(vertices)
    for u, v, weight in graph:
        hamiltonian.add_term(weight / 2.0, ())
        hamiltonian.add_term(-weight / 2.0, ((u, "Z"), (v, "Z")))
    return hamiltonian


def maxcut_value(vertices, edges, assignment):
    """Return the weighted cut value for a 0/1 assignment indexed by vertex."""
    graph = _normalize_graph(vertices, edges)
    if isinstance(assignment, (str, bytes)):
        raise TypeError("assignment must contain one 0/1 value per vertex")
    try:
        bits = tuple(assignment)
    except TypeError:
        raise TypeError("assignment must contain one 0/1 value per vertex")
    if len(bits) != vertices:
        raise ValueError("assignment length must equal vertices")
    for bit in bits:
        if isinstance(bit, bool):
            continue
        if not isinstance(bit, int) or bit not in (0, 1):
            raise ValueError("assignment entries must be 0 or 1")
    return float(sum(weight for u, v, weight in graph if bits[u] != bits[v]))


def solve_maxcut_bruteforce(vertices, edges):
    """Return the exact classical optimum by exhaustive enumeration.

    This transparent baseline is intentionally limited to 20 vertices
    (at most 2**20 assignments). Ties resolve to the smallest integer basis
    index. It is not a scalable optimizer or a quantum-advantage claim.
    """
    if isinstance(vertices, bool) or not isinstance(vertices, int) or vertices < 1:
        raise ValueError("vertices must be a positive integer")
    if vertices > 20:
        raise ValueError("exact MaxCut baseline is limited to twenty vertices")
    graph = _normalize_graph(vertices, edges)
    best_value = -1.0
    best_index = 0
    for basis_index in range(1 << vertices):
        value = sum(weight for u, v, weight in graph
                    if bool(basis_index & (1 << u)) != bool(basis_index & (1 << v)))
        if value > best_value:
            best_value = value
            best_index = basis_index
    assignment = tuple((best_index >> qubit) & 1 for qubit in range(vertices))
    return MaxCutResult(vertices, assignment, best_index, float(best_value),
                        1 << vertices)
