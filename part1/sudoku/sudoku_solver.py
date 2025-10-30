"""
sudoku_solver.py

Implement the function `solve_sudoku(grid: List[List[int]]) -> List[List[int]]` using a SAT solver from PySAT.
"""
import math
from pysat.formula import CNF
from pysat.solvers import Solver
from typing import List

def solve_sudoku(grid: List[List[int]]) -> List[List[int]]:
    """Solves a Sudoku puzzle using a SAT solver. Input is a 2D grid with 0s for blanks."""

    # TODO: implement encoding and solving using PySAT
    tuple_map = {}
    reverse_map = {}

    # for i in range(n):
    #     for j in range(n):
    #         grid[i][j] -= 1

    n = len(grid)
    nsqrt = (int)(math.sqrt(n))

    puzzle = [[[0 for _ in range(n)] for _ in range(n)] for _ in range(n)]

    cnf = CNF()

    counter = 1
    for i in range(n):
        for j in range(n):
            for k in range(n):
               tuple_map[(i, j, k)] = counter
               reverse_map[counter] = (i, j, k)
               counter += 1


    # Checking that each cell has a unique val
    for i in range(n):
        for j in range(n):
            for k in range(n):
                for l in range(n):
                    if(k == l):
                        continue

                    cnf.append([-tuple_map[(i, j, k)], -tuple_map[(i, j, l)]])

    # Checking that each value occurs in a row
    for i in range(n):
        for k in range(n):
            temp_clause = []

            for j in range(n):
                temp_clause.append(tuple_map[(i, j, k)])
            
            cnf.append(temp_clause)
    
    # Checking that each value occurs in a column
    for j in range(n):
        for k in range(n):
            temp_clause = []

            for i in range(n):
                temp_clause.append(tuple_map[(i, j, k)])

            cnf.append(temp_clause)
    
    # Checking that each value occurs in a square subgrid
    for i in range(nsqrt):
        for j in range(nsqrt):
            for k in range(n):
                temp_clause = []

                for ni in range(nsqrt):
                    for nj in range(nsqrt):
                        temp_clause.append(tuple_map[(i*nsqrt + ni, j*nsqrt + nj, k)])
                
                cnf.append(temp_clause)

    #Forcing initial constraints
    for i in range(n):
        for j in range(n):
            if(grid[i][j] == 0):
                continue

            k = grid[i][j]-1

            cnf.append([tuple_map[(i, j, k)]])

    with Solver(name='glucose3') as solver:
        solver.append_formula(cnf.clauses)
        if solver.solve():
            model = solver.get_model()
            for num in model:
                if(num < 0):
                    continue
                (i, j, k) = reverse_map[num]

                puzzle[i][j] = k+1

    return(puzzle)
    pass