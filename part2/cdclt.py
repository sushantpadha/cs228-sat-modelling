from pysat.formula import CNF, IDPool
from pysat.solvers import Solver
import itertools
import numpy as np


class SATCore:
    def __init__(self, clauses):
        self.clauses = clauses
        self.assignments = {}
        self.decision_level = 0

    def propagate(self):
        # implement constraint prop
        pass

    def decide(self):
        # decision procedure
        pass

    def analyze_conflict(self, conflict_clause):
        # learn and backtrack
        pass


class TheorySolver:
    def __init__(self):
        self.constraints = []

    def add_constraint(self, c):
        self.constraints.append(c)

    def check_consistency(self):
        # simple bellman ford
        return True


class CDCLT:
    def __init__(self, clauses, theory_solver):
        self.sat = SATCore(clauses)
        self.theory = theory_solver

    def solve(self):
        while True:
            conflict = self.sat.propagate()
            if conflict:
                self.sat.analyze_conflict(conflict)
                continue
            if self.all_assigned():
                return "SAT"
            self.sat.decide()
            if not self.theory.check_consistency():
                self.sat.analyze_conflict("theory_conflict")

    def all_assigned(self):
        # check if all variables assigned
        return False



# TODO
if __name__ == "__main__":
    clauses = [[1, -2], [2, 3], [-1, -3]]
    theory = TheorySolver()
    theory.add_constraint(("x", "y", 3))
    solver = CDCLT(clauses, theory)
    solver.solve()
