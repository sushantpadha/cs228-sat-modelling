from pysat.formula import CNF, IDPool
from pysat.solvers import Solver
import itertools
import numpy as np

# returns n arrays of 2^n length
# every column is a possible assignment
def generate_lit_arrays(n):
    num_vecs = 1 << n
    arrs = {}
    # generate patterns of form 00001111, 00110011, 01010101
    # where each is value taken by some x[i] over all assignments
    for i in range(n):
        period = 1 << (n - i - 1)
        pattern = np.tile(
            np.concatenate([np.zeros(period, dtype=np.uint8),
                            np.ones(period, dtype=np.uint8)]),
            1 << i
        )
        arrs[i+1] = pattern
    return arrs


def eval_cnf_literals(cnf, lit_arrays):
    num_vecs = len(next(iter(lit_arrays.values())))
    out = np.ones(num_vecs, dtype=np.uint8)

    for clause in cnf:
        clause_val = np.zeros(num_vecs, dtype=np.uint8)

        # using vectorization compute for entire 2^n assignments
        # in ~n vec ops
        for lit in clause:
            var = abs(lit)
            if lit > 0:
                clause_val |= lit_arrays[var]
            else:
                clause_val |= 1 - lit_arrays[var]

            # short-circuit: clause already true everywhere
            if clause_val.all():
                break

        out &= clause_val

        # short-circuit: CNF already false everywhere
        if not out.any():
            return out

    return out


def encode(cnfspec, n, M, debug=False):
    pool = IDPool()
    cnf = CNF()
    
    I_vars = {}
    M_vars = {}
    O_vars = {}
    C_vars = {}
    F_vars = {}

    # generate all assignments
    lit_arrays = generate_lit_arrays(n)
    F_arr = eval_cnf_literals(cnfspec, lit_arrays)
    num_vecs = len(F_arr)
    if debug:
        print("[encode] n", n, "M", M, "num_vecs", num_vecs)

    # 1
    # encode O_j_x for all input vectors and for j repr literals
    # encode F_x for circuit evaluations over all x input vectors
    for x_idx in range(num_vecs):
        # create positive literal vars and fix them
        for j in range(1, n+1):
            O_vars[(j, x_idx)] = v = pool.id(f"O_{j}_x{x_idx}")
            cnf.append([ v ] if lit_arrays[j][x_idx] else [ -v ])

        # create F_x var and fix it
        F_vars[x_idx] = f = pool.id(f"F_x{x_idx}")
        cnf.append([ f ] if F_arr[x_idx] else [ -f ])

    # 2
    # encode C_i_j_k (ith gate ke j-th input mein k source)
    # encode atmost one
    for i in range(1, M+1):
        src_dom = list(range(1, n + i))  # 1..n inputs + previous gates
        P = len(src_dom)                 # allowing arbitrary fan in
        port_dom = list(range(1, P+1))   # fan-in = #sources

        # create C vars
        for j in port_dom:
            tmp = []
            for k in src_dom:
                C_vars[(i,j,k)] = vid = pool.id(f"C_{i}_{j}_{k}")
                tmp.append(vid)

            # <= 1 constr (pairwise)
            for idx,a in enumerate(tmp):
                for b in tmp[idx+1:]:   
                    cnf.append([-a, -b])
        
        # >= 1 constr (prevent empty gates)
        all_conn = []
        for j in port_dom:
            for k in src_dom:
                all_conn.append(C_vars[(i,j,k)])
        # cnf.append(all_conn)

        
        # lexico ordering among ports of gate i
        # C_i_j1_k1 => ~C_i_j2_k2  for all j2>j1, k2<k1
        # using indexes to convey meaning

        for idx1 in range(len(port_dom)):
            j1 = port_dom[idx1]
            for idx2 in range(idx1+1, len(port_dom)):
                j2 = port_dom[idx2]
                for k1 in src_dom:
                    for k2 in src_dom:
                        if k2 < k1:
                            cnf.append([-C_vars[(i,j1,k1)], -C_vars[(i,j2,k2)]])
        
        # enforce prefix constr in gate inputs:
        # if j1 th input set, all j2<j1 must be as well
        # for prefix only need to add j2=j1-1 constr
        for idx in range(1, len(port_dom)):  # skip j=0
            j = port_dom[idx]
            prev_j = port_dom[idx-1]      # trivial but conveys meaning
            prev_srcdom = [C_vars[(i,prev_j,kk)] for kk in src_dom]
            for k in src_dom:
                cnf.append([-C_vars[(i,j,k)]] + prev_srcdom)
        
    # 3
    # encode NAND semantics
    for i in range(1, M+1):
        src_dom = list(range(1, n + i))
        P = len(src_dom)

        for x_idx in range(num_vecs):
            Iids = []
            # create O vars for gates
            # gate i output on X = O_{n+1}_x{X}
            O_vars[(n+i, x_idx)] = Oid = pool.id(f"O_{n+i}_x{x_idx}")

            for j in range(1, P+1):
                # I_i_j_x = boolean val of j-th input of gate i on vector x
                Iid = pool.id(f"I_{i}_{j}_x{x_idx}")
                I_vars[(i,j,x_idx)] = Iid
                Iids.append(Iid)

                Mids = []
                # M_i_j_k_x
                # = mask var that repr if j-th input of gate i on vector x
                #   is true wrt source k
                # this is used to compactly represent I_i_j_x later
                for k in src_dom:
                    Mid = pool.id(f"M_{i}_{j}_{k}_x{x_idx}")
                    M_vars[(i,j,k,x_idx)] = Mid
                    Cid = C_vars[(i,j,k)]
                    src = O_vars[(k, x_idx)]

                    # encode M = C ^ src
                    cnf.append([-Cid, -src, Mid])
                    cnf.append([Cid, -Mid])
                    cnf.append([src, -Mid])

                    Mids.append(Mid)
                
                
                # I_i_j_x = OR OVER ALL k ( M_i_j_k_x )
                cnf.append([-Iid] + Mids)
                for Mid in Mids:
                    cnf.append([-Mid, Iid])

            # encode O_i_x = NAND(I_i_j_x forall j)
            
            # FORALL j: I_i_j_x OR O_i_x
            # ~I_i_1_x ... OR ~I_i_jmax_x OR ~O_i_x
            cnf.append([-ii for ii in Iids] + [-Oid])
            for Iid in Iids:
                cnf.append([Iid, Oid])
    
    # 4
    # Global Output selector: allow the final output to be exactly one source
    # SEL_k == True  => for ALL x_idx: O_vars[(k,x_idx)] == F_vars[x_idx]
    SEL_vars = {}
    sel_list = []

    # create one selector per possible source (inputs 1..n and gates n+1..n+M)
    for k in range(1, n + M + 1):
        sid = pool.id(f"SEL_{k}")
        SEL_vars[k] = sid
        sel_list.append(sid)

    # exactly-one across all sources
    # at least one selected:
    cnf.append(sel_list)
    # at most one (pairwise)
    for idx_a, a in enumerate(sel_list):
        for b in sel_list[idx_a+1:]:
            cnf.append([-a, -b])

    # tie selection to equality with F_x FOR ALL input vectors
    for x_idx in range(num_vecs):
        Fx = F_vars[x_idx]
        for k in range(1, n + M + 1):
            sid = SEL_vars[k]
            Ok = O_vars[(k, x_idx)]
            # if selected then Ok == Fx (for this x_idx)
            cnf.append([-sid, -Ok, Fx])
            cnf.append([-sid, Ok, -Fx])

    # return SEL_vars too so caller/decoder can inspect selected output
    return cnf, pool, C_vars, O_vars, F_vars, SEL_vars



def solve(cnf, solver_name='g3', verbose=True):
    """
    Returns model if sat, None otherwise
    """
    with Solver(name=solver_name, bootstrap_with=cnf) as s:
        sat = s.solve()
        if verbose:
            print("[solve] SAT?", sat)
        if not sat:
            return None
        model = s.get_model()
        if verbose:
            print("[solve] model len:", len(model))
        return model


def decode(model, C_vars, M, n, SEL_vars=None, verbose=True):
    if model is None:
        print("[decode] UNSAT")
        return None
    setvars = set(v for v in model if v>0)
    gates = {}
    for i in range(1, M+1):
        src_dom = list(range(1, n+i))
        P = len(src_dom)
        conns = set()
        for j in range(1, P+1):
            found = [k for k in src_dom if C_vars[(i,j,k)] in setvars]
            if found:
                x = found[0]
                conns.add(x)
        gates[i] = conns

    out_sel = None
    if SEL_vars is not None:
        # SEL_vars is mapping k -> sel_vid
        for k, sel_vid in SEL_vars.items():
            if sel_vid in setvars:
                out_sel = k
                break
    if verbose:
        for i in range(1, M+1):
            s = ""
            for x in gates[i]:
                s+=f"x{x}" if x<=n else f"G{x-n}"
                s+=", "
            print(f"G{i} = NAND({s[:-2]})")

        if out_sel is None:
            print("OUT = <none selected?> (unexpected)")
        else:
            if out_sel <= n:
                src = f"x{out_sel}"
            else:
                src = f"G{out_sel - n}"
            print(f"OUTPUT = {src}")
            print(f"Total NAND gates used: {M}")

    return gates, out_sel


def debug_print(cnf, pool, C_vars, O_vars, F_vars, SEL_vars=None):
    print("[Debug] #clauses:", len(cnf.clauses))
    print("[Debug] #vars:", pool.top)
    print("[Debug] #C_vars:", len(C_vars))
    print("[Debug] #O_vars:", len(O_vars))
    print("[Debug] #F_vars:", len(F_vars))
    if SEL_vars is not None:
        print("[Debug] #SEL_vars:", len(SEL_vars))



def test_circuit(gates, n, cnfspec, out_sel):
    """
    sim the decoded circuit for all 2^n inputs for verific
    """
    print("\n[Test] Verifying circuit correctness...")
    # generate lit arrays and expected f values
    lit_arrays = generate_lit_arrays(n)
    expected_outputs = eval_cnf_literals(cnfspec, lit_arrays)
    num_vecs = 1 << n
    M = len(gates)

    # simulate the circuit for each input vector
    circuit_outputs = []
    for x_idx in range(num_vecs):
        gate_values = {}
        
        # eval gates
        for i in range(1, M + 1):
            gate_inputs = gates.get(i, [])
            
            input_values = []
            for source_k in gate_inputs:
                if source_k <= n: # x1..xn
                    input_values.append(lit_arrays[source_k][x_idx])
                else:  # g1..gM
                    input_values.append(gate_values[source_k - n])
            
            # compute NAND
            if not input_values:  # empty nand is 1
                gate_output = 1
            else:
                # out = 0 if all inputs 1 else 1
                all_inputs_true = all(val == 1 for val in input_values)
                gate_output = 0 if all_inputs_true else 1
            
            gate_values[i] = gate_output

        # final output selection: out_sel is single source k
        if out_sel is None:
            # fallback old behavior (shouldn't happen)
            circuit_outputs.append(gate_values.get(M, 0))
        else:
            if out_sel <= n:
                circuit_outputs.append(lit_arrays[out_sel][x_idx])
            else:
                circuit_outputs.append(gate_values[out_sel - n])



    # compare with expected outputs
    if np.array_equal(circuit_outputs, expected_outputs):
        print("✅ [Test]")
        return True
    else:
        print("❌ [Test]")
        # find and print the first counterexample
        for i in range(num_vecs):
            if circuit_outputs[i] != expected_outputs[i]:
                inputs = {f"x{k}": lit_arrays[k][i] for k in range(1, n + 1)}
                print(f"- Counter: {inputs}")
                print(f"  - Actual: {circuit_outputs[i]}")
                print(f"  - Expected:  {expected_outputs[i]}")
                break
        return False



if __name__ == "__main__":
    # cnfspec = [[-1, 2], [3, 2]]; n = 3; M = 4
    # cnfspec = [[-1, 2]]; n = 2; M = 2
    # cnfspec = [[1, 1]]; n= 1; M= 0;

    m = int(input().strip())

    clauses = []
    max_var = 0

    for _ in range(m):
        line = input().strip()
        nums = [int(x) for x in line.split()]
        clauses.append(tuple(nums))
        for lit in nums:
            max_var = max(max_var, abs(lit))
    
    n = max_var
    cnfspec = clauses

    # loop over all possible max gate values M and break at first success
    for M in range(1, n*3 + 1):
        cnf, pool, C_vars, O_vars, F_vars, SEL_vars = encode(cnfspec, n, M, debug=False)

        # debug_print(cnf, pool, C_vars, O_vars, F_vars)

        model = solve(cnf, solver_name="g3", verbose=False)
        if model:
            gates, out_sel = decode(model, C_vars, M, n, SEL_vars, verbose=True)
            # check = test_circuit(gates, n, cnfspec, out_sel)
            # if (check):
            #     break
            break
