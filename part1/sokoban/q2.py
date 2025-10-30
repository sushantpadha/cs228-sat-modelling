"""
Sokoban Solver using SAT (Boilerplate)
--------------------------------------
Instructions:
- Implement encoding of Sokoban into CNF.
- Use PySAT to solve the CNF and extract moves.
- Ensure constraints for player movement, box pushes, and goal conditions.

Grid Encoding:
- 'P' = Player
- 'B' = Box
- 'G' = Goal
- '#' = Wall
- '.' = Empty space
"""

from pysat.formula import CNF
from pysat.solvers import Solver

# Directions for movement
DIRS = {'U': (-1, 0), 'D': (1, 0), 'L': (0, -1), 'R': (0, 1)}


class SokobanEncoder:
    def __init__(self, grid, T):
        """
        Initialize encoder with grid and time limit.

        Args:
            grid (list[list[str]]): Sokoban grid.
            T (int): Max number of steps allowed.
        """
        self.grid = grid
        self.T = T
        self.N = len(grid)
        self.M = len(grid[0])

        self.goals = []
        self.boxes = []
        self.player_start = None

        # TODO: Parse grid to fill self.goals, self.boxes, self.player_start
        self._parse_grid()

        self.num_boxes = len(self.boxes)
        self.cnf = CNF()

    def _parse_grid(self):
        """Parse grid to find player, boxes, and goals."""
        # TODO: Implement parsing logic
        for i in range(self.N):
            for j in range(self.M):
                if (self.grid[i][j] == 'P'):
                    self.player_start = (i,j)
                elif (self.grid[i][j] == 'G'):
                    self.goals.append((i,j))
                elif (self.grid[i][j] == 'B'):
                    self.boxes.append((i,j))
        
        self.num_boxes = len(self.boxes)

    # ---------------- Variable Encoding ----------------
    def var_player(self, x, y, t):
        """
        Variable ID for player at (x, y) at time t.
        """
        # TODO: Implement encoding scheme
        # P(t,x,y) = t * M * N  +  x * M  +  y + 1
        # y varies fastest, t slowest
        # 0<= y < M, 0<= x < N, 0<= t <= T
        # 1 <= P <= TMN + (N-1)M + M-1 + 1 = k + 1
        M,N = self.M, self.N
        return t*M*N + x*M + y + 1

    def var_box(self, b, x, y, t):
        """
        Variable ID for box b at (x, y) at time t.
        """
        # TODO: Implement encoding scheme
        # Q(t,x,y) = P_max + 1 + ..(same).. + b*(T+1)*M*N
        T, M, N = self.T, self.M, self.N

        k = T*M*N + (N-1)*M + (M-1) + 1  # P_max

        return b*(T+1)*M*N + t*M*N + x*M + y + k + 1

    # ---------------- Encoding Logic ----------------
    def encode(self):
        """
        Build CNF constraints for Sokoban:
        - Initial state
        - Valid moves (player + box pushes)
        - Non-overlapping boxes
        - Goal condition at final timestep
        """
        # TODO: Add constraints for:
        cnf = self.cnf
        M = self.M
        N = self.N
        T = self.T
        boxes = self.boxes
        goals = self.goals
        p0 = self.player_start
        p = self.var_player
        q = self.var_box
        grid = self.grid

        # 1. Initial conditions

        # player start
        cnf.append([p(*p0, 0)])

        # box start
        for b,bij in enumerate(boxes):
            cnf.append([q(b,*bij, 0)])

        # wall blocks - NMTB
        for i in range(N):
            for j in range(M):
                for t in range(T+1):
                    if (grid[i][j] == '#'):
                        # boxes
                        for b,bij in enumerate(boxes):
                            cnf.append([-q(b, i, j, t)])
                        # player
                        cnf.append([-p(i, j, t)])
        

        # for all t, player must be somewhere
        # for all t, for all boxes, box must be somewhere
        # NMTB
        for t in range(T+1):
            tmp = []
            for i in range(N):
                for j in range(M):
                    tmp.append(p(i,j,t))

            cnf.append(tmp)

            for b,bij in enumerate(boxes):
                ttmp = []
                for i in range(N):
                    for j in range(M):
                        ttmp.append(q(b,i,j,t))
                cnf.append(ttmp)
        

        # for all t, for all positions, if a player is there, he cant be elsewhere
        # for all t, for all positions, for all boxes if a box is there, it cant be elsewhere
        # NNMMTB
        for t in range(T+1):
            for i in range(N):
                for j in range(M):
                    for ii in range(N):
                        for jj in range(M):
                            # p(i,j,t) -> not of p(ii,jj,t)
                            if (i==ii and j==jj): continue
                            cnf.append([-p(i,j,t), -p(ii,jj,t)])
                            for b,bij in enumerate(boxes):
                                cnf.append([-q(b,i,j,t), -q(b,ii,jj,t)])


        # 2. Player movement
        # AND_over_all ( not p(i,j,t) or p(ij+d, t+1))
        # Note: add d=0 as well since player may not want to move at all
        # modify `decode` to skip those
        # NMT

        for i in range(N):
            for j in range(M):
                for t in range(T):
                    tmp = [-p(i,j,t), p(i,j,t+1)] # can stay there
                    for dx,dy in DIRS.values():
                        (ii, jj) = (i+dx, j+dy)
                        if (0 <= ii < N and 0 <= jj < M):
                            tmp.append(p(ii,jj,t+1))
                    cnf.append(tmp)

        # 3. Box movement (push rules)
        # dont move box unless moved
        #   for all i,j,t,b: q(b,ij,t) ^ -p(ij,t+1) -> q(b,ij,t+1)
        # move box if moved
        #   for all i,j,t,d: 
        #       if move is valid (doesnt push it outside border):
        #           p(ijt) ^ q(b,ij+d,t) ^ p(ij+d,t+1) -> q(b,ij+2d,t+1)
        #       else:
        #           p(ij,t) ^ q(b,ij+d,t) -> -p(ij+d, t+1)
        # NMTB

        for i in range(N):
            for j in range(M):
                for t in range(T):
                    for b, bij in enumerate(boxes):
                        cnf.append([-q(b,i,j,t), p(i,j,t+1), q(b, i, j, t+1)])

                        for dx,dy in DIRS.values():
                            ii, jj = i+dx, j+dy
                            iii, jjj = i+dx+dx, j+dy+dy
                            
                            # invalid move (forbid it)
                            if (iii < 0 or iii >= N or jjj < 0 or jjj >= M):
                                cnf.append([-p(i, j, t), -q(b, ii, jj, t), -p(ii, jj, t+1)])
                            # valid move (push box)
                            else:
                                cnf.append([-p(i,j,t), -q(b, ii, jj, t), -p(ii, jj, t+1), q(b, iii, jjj, t+1)])
        

        # 4. Non-overlap constraints
        # for all i,j,t distinct boxes cant overlap
        # " " " player cant overlap with a box (redundant so commenting for now)
        # NMTBB
        for i in range(N):
            for j in range(M):
                for t in range(T+1):
                    for b,bij in enumerate(boxes):
                        cnf.append([-q(b,i,j,t), -p(i,j,t)])
                        for bb,bbij in enumerate(boxes):
                            if b==bb: continue
                            cnf.append([-q(b,i,j,t), -q(bb, i, j, t)])
                            

        # 5. Goal conditions
        # every box must be on a goal cell
        # BB
        for b, bij in enumerate(boxes):
            tmp = []
            for gij in goals:
                tmp.append(q(b, *gij, T))
            cnf.append(tmp)

        # 6. Other conditions
        return cnf


def decode(model, encoder):
    """
    Decode SAT model into list of moves ('U', 'D', 'L', 'R').

    Args:
        model (list[int]): Satisfying assignment from SAT solver.
        encoder (SokobanEncoder): Encoder object with grid info.

    Returns:
        list[str]: Sequence of moves.
    """
    N, M, T = encoder.N, encoder.M, encoder.T
    cnf = encoder.cnf
    boxes = encoder.boxes
    goals = encoder.goals
    p0 = encoder.player_start
    p = encoder.var_player
    q = encoder.var_box
    grid = encoder.grid

    K = T*M*N + (N-1)*M + (M-1) + 1

    # given player encoding, return (i,j,t)
    def pinv(n):
        n -= 1
        t = n // (M*N)
        n -= t*M*N
        i = n // M
        n -= i*M
        j = n
        return (i,j,t)

    # given box encoding, return (b,i,j,t)
    def qinv(n):
        n -= 1 + K
        b = n // ((T+1)*M*N)
        n -= b * (T+1) * M * N

        (i,j,t) = pinv(n+1)
        return (b,i,j,t)


    # TODO: Map player positions at each timestep to movement directions
    
    player_posns = {}  # map time to position
    moves = {}  # map time to move
    for var in model:
        if (var<0): continue
        if (var <= K):
            # print(pinv(var))
            (i,j,t) = pinv(var)
            player_posns[t] = (i,j)

            if player_posns.get(t-1):
                previ, prevj = player_posns[t-1]
                if (previ == i - 1 and prevj == j):
                    moves[t-1] = 'D'
                elif (previ == i + 1 and prevj == j):
                    moves[t-1] = 'U'
                elif (previ == i and prevj == j - 1):
                    moves[t-1] = 'R'
                elif (previ == i and prevj == j + 1):
                    moves[t-1] = 'L'
                elif (previ == i and prevj == j):  # player doesnt move
                    moves[t-1] = 'S'

        else:
            # print(qinv(var))
            pass

    moves_list = []
    for t in range(T):
        m = moves.get(t, 'S')
        if (m != 'S'):  # only valid
            moves_list.append(m)
    
    return moves_list


def solve_sokoban(grid, T):
    """
    DO NOT MODIFY THIS FUNCTION.

    Solve Sokoban using SAT encoding.

    Args:
        grid (list[list[str]]): Sokoban grid.
        T (int): Max number of steps allowed.

    Returns:
        list[str] or "unsat": Move sequence or unsatisfiable.
    """
    encoder = SokobanEncoder(grid, T)
    cnf = encoder.encode()

    with Solver(name='g3') as solver:
        solver.append_formula(cnf)
        if not solver.solve():
            return -1

        model = solver.get_model()
        if not model:
            return -1

        return decode(model, encoder)


