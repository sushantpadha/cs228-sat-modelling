# SAT and SMT for Problem Solving and Design
This repository contains implementations of logical encodings for solving combinatorial puzzles, circuit synthesis, and system verification. The project is divided into two main parts.

Currently report only includes part 1.

- **Part 1 (Completed):** SAT-based encodings for discrete problems (Sudoku, Sokoban) and minimal logic synthesis (NAND). Based on a course assignment for the CS 228 course.

- **Part 2 (In Progress):** Implementing a prototype CDCL(T) framework integrating theory propagation and conflict learning for
equality and linear arithmetic, linking SAT solving with SMT-style reasoning and optimization.

## Part 1: SAT Encodings

1. Implement sudoku solver via CNF SAT encodings solved using glucose3 solver with PySAT

2. Implement more complex gameplay mechanics of sokoban, again encoded as a CNF input to a SAT solver
   
3. Implement minimal NAND gate circuit synthesis for arbitrary CNF formulae. The problem is modelled as CNF SAT problem using Tseiting encodings and gate-level, connection, gate-output based encoding to enable SAT based solving of this problem.

## Part 2: SMT Design (In Progress)

The goal is to design a prototype CDCL(T) framework that integrates propositional conflict-driven
clause learning (CDCL) with a lightweight theory solver for linear arithmetic with equality. It includes:
- A propositional SAT solver
- Extending it to handle theory atoms
- Integrating both layers into unified solver


## Instructions
TODO
