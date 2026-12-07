import unittest

from idiot.quenting import (
    maxcut_hamiltonian,
    maxcut_value,
    solve_maxcut_bruteforce,
)


class QuentingQ56MaxCutTests(unittest.TestCase):
    def test_hamiltonian_matches_cut_value_for_every_basis_state(self):
        vertices = 3
        edges = ((0, 1), (1, 2, 2.0), (0, 2, 0.5))
        hamiltonian = maxcut_hamiltonian(vertices, edges)
        for basis_index in range(1 << vertices):
            state = [0j] * (1 << vertices)
            state[basis_index] = 1.0 + 0j
            assignment = tuple((basis_index >> q) & 1 for q in range(vertices))
            self.assertAlmostEqual(
                hamiltonian.energy(state),
                maxcut_value(vertices, edges, assignment),
                places=12,
            )

    def test_weighted_triangle_exact_baseline(self):
        edges = ((0, 1, 1.0), (1, 2, 2.0), (0, 2, 3.0))
        result = solve_maxcut_bruteforce(3, edges)
        self.assertEqual(result.vertices, 3)
        self.assertEqual(result.evaluated_assignments, 8)
        self.assertEqual(result.basis_index, sum(
            bit << q for q, bit in enumerate(result.assignment)
        ))
        self.assertAlmostEqual(result.cut_value, 5.0)
        self.assertAlmostEqual(maxcut_value(3, edges, result.assignment), 5.0)

    def test_unit_weight_single_edge_and_deterministic_tie_break(self):
        result = solve_maxcut_bruteforce(2, ((0, 1),))
        self.assertEqual(result.assignment, (1, 0))
        self.assertEqual(result.basis_index, 1)
        self.assertEqual(result.cut_value, 1.0)

    def test_hamiltonian_is_fresh_and_input_graph_is_unchanged(self):
        edges = [(1, 0, 2.0)]
        first = maxcut_hamiltonian(2, edges)
        second = maxcut_hamiltonian(2, edges)
        self.assertIsNot(first, second)
        self.assertEqual(edges, [(1, 0, 2.0)])
        self.assertEqual(first.terms, second.terms)

    def test_invalid_graphs_and_assignments_fail_closed(self):
        with self.assertRaises(ValueError):
            maxcut_hamiltonian(0, ((0, 1),))
        with self.assertRaises(ValueError):
            maxcut_hamiltonian(2, ())
        with self.assertRaises(TypeError):
            maxcut_hamiltonian(2, None)
        with self.assertRaises(ValueError):
            maxcut_hamiltonian(2, ((0, 0),))
        with self.assertRaises(ValueError):
            maxcut_hamiltonian(2, ((0, 2),))
        with self.assertRaises(ValueError):
            maxcut_hamiltonian(2, ((0, 1), (1, 0)))
        with self.assertRaises(ValueError):
            maxcut_hamiltonian(2, ((0, 1, 0.0),))
        with self.assertRaises(ValueError):
            maxcut_hamiltonian(2, ((0, 1, float("inf")),))
        with self.assertRaises(TypeError):
            maxcut_value(2, ((0, 1),), "01")
        with self.assertRaises(ValueError):
            maxcut_value(2, ((0, 1),), (0,))
        with self.assertRaises(ValueError):
            maxcut_value(2, ((0, 1),), (0, 2))
        with self.assertRaises(ValueError):
            solve_maxcut_bruteforce(21, ((0, 1),))


if __name__ == "__main__":
    unittest.main()
